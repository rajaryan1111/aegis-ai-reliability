"""Verify the native qualification, merged P3 gate and private live guest registration."""

import hashlib
import json
import os
import stat
import subprocess
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from shutil import disk_usage
from uuid import UUID

from research.experiments.feasibility.host_preflight import RESERVE_BYTES
from research.experiments.p4.qualify_host import IMAGE, validate_capture
from research.experiments.p4.target_store import canonical

SCOPE = ("tenant", "target", "incident")
REPOSITORY = "rajaryan1111/aegis-ai-reliability"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def private_read(path: Path) -> bytes:
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise PermissionError("owner-private regular file required")
    return path.read_bytes()


def create_file(path: Path, raw: bytes):
    with path.open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def qualification(directory: Path) -> dict:
    names = ("runtime.json", "samples.jsonl", "observations.jsonl")
    raw = {name: private_read(directory / name) for name in names}
    cfg = json.loads(raw["runtime.json"])
    c = cfg["configuration"]
    command = c["initProcess"]
    source = Path(__file__).with_name("qualification_guest.py").read_text()
    if not (
        cfg["status"]["state"] == "stopped"
        and c["image"]["descriptor"]["digest"] == IMAGE.split("@")[1]
        and c["readOnly"] is True
        and c["capDrop"] == ["ALL"]
        and c["resources"]["cpus"] == 1
        and c["resources"]["memoryInBytes"] == 256 * 2**20
        and command["executable"] == "python"
        and command["arguments"] == ["-I", "-B", "-c", source]
        and command["user"]["raw"]["userString"] == "65534:65534"
        and c["mounts"]
        == [
            {
                "destination": "/tmp",
                "options": [],
                "source": "tmpfs",
                "type": {"tmpfs": {}},
            }
        ]
        and not any(
            c[k]
            for k in (
                "capAdd",
                "networks",
                "publishedPorts",
                "publishedSockets",
                "virtualization",
                "ssh",
            )
        )
    ):
        raise ValueError("qualification confinement mismatch")
    samples = [json.loads(line) for line in raw["samples.jsonl"].splitlines()]
    if (
        len(samples) < 2
        or samples[0]["elapsed"] != 0
        or not 600 <= samples[-1]["elapsed"] <= 660
        or any(not 0 < b["elapsed"] - a["elapsed"] <= 15 for a, b in pairwise(samples))
        or min(s["free_bytes"] for s in samples) < RESERVE_BYTES
    ):
        raise ValueError("qualification samples, reserve or swap growth")
    validate_capture(raw["observations.jsonl"], samples, datetime.now(UTC))
    return {name: digest(data) for name, data in raw.items()}


def restore_evidence(guest):
    from research.experiments.p4.guest_transport import OBSERVER, RELAY, TARGET

    raw = private_read(guest.directory / "guest-verification.json")
    evidence = json.loads(raw)
    archive = guest.directory / "stopped-state.sqlite3"
    if not 0 < archive.stat().st_size <= 32 * 2**20:
        raise ValueError("invalid recovery archive size")
    backup = private_read(archive)
    checksum = digest(backup)
    scope = {k: guest.config[k] for k in SCOPE}
    signer = digest(
        ("aegis-approver " + guest.config["approver_public_key"] + "\n").encode()
    )
    roles = []
    for identity in (TARGET, OBSERVER, RELAY):
        uid, gid = map(int, identity.split(":"))
        roles.append(
            {
                "uid": uid,
                "gid": gid,
                "key_sha256": signer,
                "can_read": identity != RELAY,
                "can_write": identity == TARGET,
            }
        )
    expected = {
        "state": dict(**scope, generation=1, fault=1),
        "identities": roles,
        "unsigned_denied": True,
        "restarted": True,
        "stopped_restore": {
            "source_sha256": checksum,
            "restored_sha256": checksum,
            "bytes": len(backup),
        },
    }
    if canonical(expected) != canonical(evidence):
        raise ValueError("guest restore or access proof mismatch")
    return digest(raw)


def enroll(guest, qualification_dir: Path):
    if guest.config["purpose"] != "live":
        raise PermissionError("live guest registration required")
    guest.verify()
    scope = {k: str(UUID(guest.config[k])) for k in SCOPE}
    report = json.loads(
        subprocess.check_output(
            [
                "gh",
                "pr",
                "view",
                "4",
                "--repo",
                REPOSITORY,
                "--json",
                "state,baseRefName,mergeCommit",
            ],
            timeout=20,
        )
    )
    if report["state"] != "MERGED" or report["baseRefName"] != "main":
        raise PermissionError("P3 owner acceptance and merge pending")
    merge = report["mergeCommit"]["oid"]
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", merge, "refs/remotes/origin/main"],
        check=True,
        timeout=5,
    )
    key = guest.config["approver_public_key"].split()
    if len(key) < 2 or key[0] != "ssh-ed25519":
        raise PermissionError("Ed25519 owner enrollment required")
    record = {
        **scope,
        "guest_sha256": digest(private_read(guest.directory / "guest.json")),
        "qualification_dir": str(qualification_dir.resolve()),
        "qualification": qualification(qualification_dir),
        "accepted_p3_merge": merge,
        "restore_evidence_sha256": restore_evidence(guest),
        "signer": " ".join(key[:2]),
    }
    create_file(guest.directory / "enrollment.json", canonical(record))
    return record


def admitted(guest):
    record = json.loads(private_read(guest.directory / "enrollment.json"))
    if (
        guest.config["purpose"] != "live"
        or record["guest_sha256"]
        != digest(private_read(guest.directory / "guest.json"))
        or record["restore_evidence_sha256"] != restore_evidence(guest)
        or record["qualification"] != qualification(Path(record["qualification_dir"]))
        or disk_usage(guest.directory).free < RESERVE_BYTES
        or any(guest.config[k] != record[k] for k in SCOPE)
    ):
        raise PermissionError("qualification or guest registration changed")
    guest.verify()
    return record
