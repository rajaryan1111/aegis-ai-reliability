"""Publish and read a scoped, owner-pinned copy of the P4 guest audit journal."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

from aegis.api import read_file
from research.experiments.p4.target_store import canonical

SCOPE = ("tenant", "target", "incident")
CAP = 2 << 20
HEAD = "viewer.json"


def private_directory(directory: Path):
    info = directory.lstat()
    if (
        not directory.is_absolute()
        or not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("expected private owner-controlled directory")


def digest(value):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError("invalid digest")
    return value


def check_scope(value, scope):
    if isinstance(value, dict):
        if any(k in value and value[k] != scope[k] for k in SCOPE):
            raise ValueError("evidence outside registered trial")
        for child in value.values():
            check_scope(child, scope)
    elif isinstance(value, list):
        for child in value:
            check_scope(child, scope)


def journal(raw, scope, expected):
    if not raw or hashlib.sha256(raw).hexdigest() != digest(expected):
        raise ValueError("journal snapshot digest mismatch")
    previous = "0" * 64
    entries = []
    for seq, line in enumerate(raw.splitlines(keepends=True), 1):
        row = json.loads(line)
        if (
            not isinstance(row, dict)
            or set(row) != {"seq", "previous", "at_ns", "event", *SCOPE, "data", "hash"}
            or canonical(row) + b"\n" != line
            or type(row["seq"]) is not int
            or row["seq"] != seq
            or row["previous"] != previous
            or type(row["at_ns"]) is not int
            or not 0 < row["at_ns"] < 253402300800 * 10**9
            or not isinstance(row["event"], str)
            or not isinstance(row["data"], dict)
        ):
            raise ValueError("invalid journal entry")
        check_scope(row, scope)
        previous = hashlib.sha256(
            canonical({k: v for k, v in row.items() if k != "hash"})
        ).hexdigest()
        if row["hash"] != previous:
            raise ValueError("broken journal chain")
        entries.append(row)
    return entries


def registration(directory):
    private_directory(directory)
    raw = read_file(directory / HEAD, 4096, private=True)
    data = json.loads(raw)
    if (
        canonical(data) != raw
        or set(data) != {"registration", *SCOPE, "sha256"}
        or any(str(UUID(data[k])) != data[k] for k in ("registration", *SCOPE))
    ):
        raise ValueError("invalid viewer registration")
    digest(data["sha256"])
    return data


def replace_private(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def publish(directory, source, scope, expected):
    """Called by the owner outside the HTTP process, with a separately verified digest."""
    if set(scope) != set(SCOPE) or any(str(UUID(scope[k])) != scope[k] for k in SCOPE):
        raise ValueError("invalid trial scope")
    raw = read_file(source, CAP, private=True)
    journal(raw, scope, expected)
    directory.mkdir(mode=0o700, exist_ok=True)
    private_directory(directory)
    # Serialize extensions to prevent two concurrent publishers rolling back a newer head.
    lock_fd = os.open(
        directory / ".publish.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
    )
    with os.fdopen(lock_fd, "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            old = registration(directory)
        except FileNotFoundError:
            old = None
        grant = str(uuid4())
        if old:
            if any(old[k] != scope[k] for k in SCOPE):
                raise ValueError("use a separate private directory for each trial")
            previous = read_file(directory / old["sha256"], CAP, private=True)
            if hashlib.sha256(previous).hexdigest() != old[
                "sha256"
            ] or not raw.startswith(previous):
                raise ValueError("snapshot must extend registered history")
            grant = old["registration"]
        replace_private(directory / expected, raw)
        replace_private(
            directory / HEAD,
            canonical({**scope, "registration": grant, "sha256": expected}),
        )


def snapshot(directory, bound):
    current = registration(directory)
    if any(current[k] != bound[k] for k in ("registration", *SCOPE)):
        raise ValueError("viewer registration changed")
    raw = read_file(directory / current["sha256"], CAP, private=True)
    rows = journal(raw, {k: current[k] for k in SCOPE}, current["sha256"])
    if bound["sha256"] != current["sha256"]:
        pin = digest(bound["sha256"])
        prefix = read_file(directory / pin, CAP, private=True)
        if hashlib.sha256(prefix).hexdigest() != pin or not raw.startswith(prefix):
            raise ValueError("journal does not extend trusted checkpoint")
    if registration(directory) != current:
        raise ValueError("viewer registration changed")
    return current["sha256"], rows


def verify_signed_checkpoint(directory, expected, signers, signature):
    """Verify an auditor's detached signature of the exact retained native journal."""
    scope = registration(directory)
    raw = read_file(directory / digest(expected), CAP, private=True)
    journal(raw, {k: scope[k] for k in SCOPE}, expected)
    subprocess.run(
        [
            "/usr/bin/ssh-keygen",
            "-Y",
            "verify",
            "-f",
            str(signers),
            "-I",
            "aegis-auditor",
            "-n",
            "aegis-native-audit-v1",
            "-s",
            str(signature),
        ],
        input=raw,
        stdout=subprocess.DEVNULL,
        check=True,
        timeout=5,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--sha256", required=True, help="digest from the trusted host")
    for key in SCOPE:
        parser.add_argument("--" + key, required=True, type=UUID)
    args = parser.parse_args()
    publish(
        args.directory,
        args.journal,
        {k: str(getattr(args, k)) for k in SCOPE},
        args.sha256,
    )


if __name__ == "__main__":
    main()
