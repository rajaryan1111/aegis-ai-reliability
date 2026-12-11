"""Provision an Apple Container fixture using only the enrolled OpenSSH public key."""

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

from research.experiments.feasibility.host_preflight import RESERVE_BYTES
from research.experiments.p4.guest_transport import (
    APP,
    OBSERVER,
    PYTHON,
    RELAY,
    TARGET,
    Guest,
)
from research.experiments.p4.qualify_host import IMAGE

APK_SHA256 = "eee7a0f2e210836112fe827a6d78910dd3a5a0db31fc818c17a9b393cc4f642b"
APK_FILE = "/tmp/openssh-keygen-10.0_p1-r12.apk"
STATE = "/var/lib/aegis-target"
BASE_ARGS = [
    "--progress",
    "none",
    "--network",
    "none",
    "--no-dns",
    "--cpus",
    "1",
    "--memory",
    "256M",
]
RESTRICT = ["--read-only", "--cap-drop", "ALL", "--tmpfs", "/tmp"]
SOURCES = (
    "target_store.py",
    "health_service.py",
    "health_probe.py",
    "guest_endpoint.py",
    "observer_attestation.py",
)


def public_key(path):
    if path.suffix != ".pub" or path.is_symlink() or path.stat().st_size > 2048:
        raise ValueError("supply an OpenSSH .pub file")
    fields = path.read_text("ascii").strip().split(maxsplit=2)
    if len(fields) < 2 or fields[0] != "ssh-ed25519":
        raise ValueError("Ed25519 public key required")
    raw = base64.b64decode(fields[1], validate=True)
    if raw[:19] != b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" or len(raw) != 51:
        raise ValueError("invalid SSH public key")
    return "ssh-ed25519 " + fields[1]


def output(*args, data=None, timeout=90):
    return subprocess.run(
        ["container", *args],
        input=data,
        check=True,
        stdout=subprocess.PIPE,
        timeout=timeout,
    ).stdout


def runtime_root():
    status = output("system", "status").decode()
    roots = re.findall(r"^paths\.appRoot\s+(.+)$", status, flags=re.MULTILINE)
    if (
        len(roots) != 1
        or not Path(roots[0]).is_absolute()
        or not Path(roots[0]).is_dir()
    ):
        raise ValueError("runtime data path unavailable")
    return Path(roots[0])


def send_file(guest, destination, data):
    output(
        "exec",
        "-i",
        guest,
        *PYTHON,
        "-c",
        "from pathlib import Path; import sys; p=Path(sys.argv[1]); p.write_bytes(sys.stdin.buffer.read()); p.chmod(0o444)",
        destination,
        data=data,
    )


def stopped_copy(guest):
    root = Path(guest.config["runtime_volume"])
    if (
        min(shutil.disk_usage(root).free, shutil.disk_usage(guest.directory).free)
        < RESERVE_BYTES + 128 * 2**20
    ):
        raise ValueError("insufficient restore headroom")
    volume = guest.config["volume"]
    listing = json.loads(output("ls", "--all", "--format", "json"))
    records = [v for v in listing if v["id"] == guest.name]
    if len(records) != 1 or records[0]["status"]["state"] != "stopped":
        raise ValueError("stop the original guest before snapshot")
    if any(
        v["status"]["state"] != "stopped"
        and any(
            m["type"].get("volume", {}).get("name") == volume
            for m in v["configuration"]["mounts"]
        )
        for v in listing
    ):
        raise ValueError("source volume in use")
    template = ["run", "--rm", *BASE_ARGS, *RESTRICT, "--entrypoint", PYTHON[0]]
    image = guest.config["image"]
    descriptor = json.loads(output("image", "inspect", image))[0]["configuration"][
        "descriptor"
    ]["digest"]
    if descriptor != guest.config["image_sha256"]:
        raise ValueError("registered image has changed")

    def snapshot(mounted):
        return output(
            *template,
            "--user",
            OBSERVER,
            "--volume",
            mounted + ":" + STATE + ":ro",
            image,
            *PYTHON[1:],
            APP,
            "snapshot",
        )

    original = snapshot(volume)
    if not 0 < len(original) <= 32 * 2**20:
        raise ValueError("invalid snapshot size")
    digest = hashlib.sha256(original).hexdigest()
    with (guest.directory / "stopped-state.sqlite3").open("xb") as archive:
        archive.write(original)
        archive.flush()
        os.fsync(archive.fileno())
    clone = "aegis-verify-" + uuid4().hex[:12]
    output("volume", "create", "-s", "32M", clone)
    try:
        output(
            *template,
            "-i",
            "--cap-add",
            "CHOWN",
            "--user",
            "0:0",
            "--volume",
            clone + ":" + STATE,
            image,
            *PYTHON[1:],
            APP,
            "restore-copy",
            digest,
            data=original,
        )
        if snapshot(clone) != original:
            raise ValueError("restored copy differs from original")
    finally:
        # This volume is created only for this comparison and never enrolled as a target.
        output("volume", "rm", clone)
    return {"source_sha256": digest, "restored_sha256": digest, "bytes": len(original)}


def check_guest(guest):
    scope = {k: guest.config[k] for k in ("tenant", "target", "incident")}
    expected = guest.observe()
    if expected != {**scope, "generation": 1, "fault": 1}:
        raise ValueError("unexpected initial state")
    # An unsigned packet is also rejected by a broken verifier. Exercise OpenSSH
    # under the actual target identity, including its read-only signer policy.
    if (
        output(
            "exec",
            "--user",
            TARGET,
            guest.name,
            "/usr/bin/ssh-keygen",
            "-Y",
            "match-principals",
            "-I",
            "aegis-approver",
            "-f",
            "/etc/aegis-target/allowed_signers",
        ).strip()
        != b"aegis-approver"
    ):
        raise ValueError("target signer policy unavailable")
    roles = []
    key_digest = hashlib.sha256(
        ("aegis-approver " + guest.config["approver_public_key"] + "\n").encode()
    ).hexdigest()
    for identity in (TARGET, OBSERVER, RELAY):
        record = json.loads(
            output("exec", "--user", identity, guest.name, *PYTHON, APP, "attest")
        )
        uid, gid = map(int, identity.split(":"))
        if record != {
            "uid": uid,
            "gid": gid,
            "key_sha256": key_digest,
            "can_read": identity != RELAY,
            "can_write": identity == TARGET,
        }:
            raise ValueError("guest role or enrolled key mismatch")
        roles.append(record)
    denial = json.loads(
        output(
            "exec",
            "-i",
            "--user",
            RELAY,
            guest.name,
            *PYTHON,
            APP,
            "forward",
            data=b"{}\nunsigned",
        )
    )
    if denial != {"error": "dispatch_denied"} or guest.observe() != expected:
        raise ValueError("unsigned request denial or state mismatch")
    return {"state": expected, "identities": roles, "unsigned_denied": True}


def provision(directory, key_file, package, scenario):
    key = public_key(key_file)
    apk = package.read_bytes()
    if hashlib.sha256(apk).hexdigest() != APK_SHA256:
        raise ValueError("unexpected Alpine verifier checksum")
    root = runtime_root()
    if (
        min(shutil.disk_usage(root).free, shutil.disk_usage(directory.parent).free)
        < RESERVE_BYTES + 2**30
    ):
        raise ValueError("insufficient preparation headroom")
    if scenario not in ("recoverable", "persistent"):
        raise ValueError("invalid fixture scenario")
    directory.mkdir(mode=0o700)
    suffix = uuid4().hex[:12]
    build, target, volume = (
        prefix + suffix for prefix in ("aegis-build-", "aegis-target-", "aegis-state-")
    )
    tag = "aegis-local/target:" + suffix
    scope = {k: str(uuid4()) for k in ("tenant", "target", "incident")}
    registration = dict(
        name=target,
        volume=volume,
        image=tag,
        runtime_volume=str(root),
        **scope,
        purpose="live",
        scenario=scenario,
        approver_public_key=key,
        qualification="pending",
    )
    # Reserve the directory before any runtime operations. Keep exact resource names for recovery.
    (directory / "preparation.json").write_text(json.dumps(registration, indent=2))
    output("run", "-d", "--name", build, *BASE_ARGS, IMAGE, "/bin/sleep", "600")
    try:
        output(
            "exec", build, "/bin/mkdir", "-p", "/opt/aegis", "/etc/aegis-target", STATE
        )
        for name in SOURCES:
            send_file(
                build, "/opt/aegis/" + name, Path(__file__).with_name(name).read_bytes()
            )
        send_file(
            build,
            "/etc/aegis-target/allowed_signers",
            ("aegis-approver " + key + "\n").encode(),
        )
        send_file(build, APK_FILE, apk)
        output("exec", build, "/sbin/apk", "verify", APK_FILE)
        output(
            "exec",
            build,
            "/sbin/apk",
            "--repositories-file",
            "/dev/null",
            "--no-network",
            "add",
            APK_FILE,
        )
        output("exec", build, "/bin/rm", APK_FILE)
        # OpenSSH resolves its real UID even for detached public-key verification.
        # Keep the same numeric credentials, with no login, password or home.
        uid, gid = TARGET.split(":")
        output("exec", build, "/usr/sbin/addgroup", "-g", gid, "aegis-state")
        output(
            "exec",
            build,
            "/usr/sbin/adduser",
            "-D",
            "-H",
            "-u",
            uid,
            "-G",
            "aegis-state",
            "-s",
            "/sbin/nologin",
            "aegis-target",
        )
        output(
            "exec",
            build,
            "/usr/sbin/adduser",
            "-D",
            "-H",
            "-u",
            OBSERVER.split(":")[0],
            "-G",
            "aegis-state",
            "-s",
            "/sbin/nologin",
            "aegis-observer",
        )
        output("stop", build)
        output("commit", build, tag)
    finally:
        output("rm", "--force", build)
    output("volume", "create", "-s", "32M", volume)
    mount = ["--volume", volume + ":" + STATE]
    output(
        "run",
        "--rm",
        *BASE_ARGS,
        *RESTRICT,
        "--cap-add",
        "CHOWN",
        "--user",
        "0:0",
        *mount,
        "--entrypoint",
        PYTHON[0],
        tag,
        *PYTHON[1:],
        APP,
        "init",
        *scope.values(),
    )
    output(
        "run",
        "-d",
        "--name",
        target,
        *BASE_ARGS,
        *RESTRICT,
        "--user",
        TARGET,
        *mount,
        "--entrypoint",
        PYTHON[0],
        tag,
        *PYTHON[1:],
        APP,
        "serve",
    )
    info = json.loads(output("inspect", target))[0]["configuration"]
    registration.update(
        image_sha256=info["image"]["descriptor"]["digest"], mounts=info["mounts"]
    )
    registration_path = directory / "guest.json"
    registration_path.write_text(json.dumps(registration, indent=2))
    registration_path.chmod(0o600)
    guest = Guest(directory)
    guest.verify()
    evidence = check_guest(guest)
    output("stop", target)
    evidence["stopped_restore"] = stopped_copy(guest)
    output("start", target)
    if check_guest(guest) != {
        k: v for k, v in evidence.items() if k != "stopped_restore"
    }:
        raise ValueError("restarted state or authority mismatch")
    registration["observer_public_key"] = (
        output("exec", "--user", OBSERVER, target, *PYTHON, APP, "observer-init")
        .decode("ascii")
        .strip()
    )
    if not re.fullmatch(
        r"ssh-ed25519 [A-Za-z0-9+/]{68} observer", registration["observer_public_key"]
    ):
        raise ValueError("invalid observer public identity")
    registration_path.write_text(json.dumps(registration, indent=2))
    output("exec", "-d", "--user", OBSERVER, target, *PYTHON, APP, "health", scenario)
    evidence["restarted"] = True
    (directory / "guest-verification.json").write_text(json.dumps(evidence, indent=2))
    return registration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--keygen-apk", type=Path, required=True)
    parser.add_argument(
        "--scenario", choices=("recoverable", "persistent"), required=True
    )
    args = parser.parse_args()
    os.umask(0o077)
    result = provision(args.directory, args.public_key, args.keygen_apk, args.scenario)
    print(json.dumps({"guest": result["name"], "scope_verified": True}))


if __name__ == "__main__":
    main()
