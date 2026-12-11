"""Read-only forensic evidence for an expired first dispatch on an enrolled fixture.

This command never changes the native journal, issues an authorization or releases
the resource lock. A positive receipt uses the existing receipt verification path.
"""

import argparse
import fcntl
import inspect
import json
import os
import subprocess
from pathlib import Path
from uuid import UUID

from research.experiments.p4.guest_transport import OBSERVER, PYTHON, Guest
from research.experiments.p4.live_admission import (
    SCOPE,
    admitted,
    create_file,
    digest,
    private_read,
)
from research.experiments.p4.live_approval import Journal, verify_signature
from research.experiments.p4.live_outbox import CONFIG
from research.experiments.p4.target_store import canonical


def read_snapshot(file, proposal, nonce):
    """Runs under the separate observer account against the local SQLite volume."""
    import fcntl
    import hashlib
    import sqlite3
    import time
    from contextlib import closing

    # The enrolled target uses BEGIN IMMEDIATE with the Unix rollback journal VFS.
    # A shared POSIX lock on SQLite's RESERVED_BYTE conflicts with that writer
    # reservation, even before its first page changes. Fail immediately on overlap.
    with file.open("rb") as volume:
        fcntl.lockf(volume, fcntl.LOCK_SH | fcntl.LOCK_NB, 1, 0x40000001)
        with closing(
            sqlite3.connect(file.as_uri() + "?mode=ro&vfs=unix", uri=True)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            if db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                raise ValueError("unrecognized SQLite locking mode")
            if [r[0] for r in db.execute("PRAGMA integrity_check")] != ["ok"]:
                raise ValueError("database integrity failure")
            state = dict(db.execute("SELECT * FROM state WHERE id=1").fetchone())
            matches = db.execute(
                "SELECT count(*) FROM receipt WHERE proposal=? OR nonce=?",
                (proposal, nonce),
            ).fetchone()[0]
            total = db.execute("SELECT count(*) FROM receipt").fetchone()[0]
            if not 0 < file.stat().st_size <= 32 * 2**20:
                raise ValueError("invalid snapshot size")
            return {
                "epoch": int(time.time()),
                "state": state,
                "matching_receipts": matches,
                "total_receipts": total,
                "database_sha256": hashlib.file_digest(volume, "sha256").hexdigest(),
            }


def guest_snapshot(guest, grant):
    # Fixed diagnostic read in the registered immutable guest. Only UUID values
    # are passed as data. The observer is denied writes to both file and directory.
    code = (
        inspect.getsource(read_snapshot)
        + """
import json, os, sys
from pathlib import Path
file = Path("/var/lib/aegis-target/state.sqlite3")
if (os.geteuid(), os.getegid()) != (10002, 10004) or any(
        os.access(p, os.W_OK) for p in (file, file.parent)):
    raise PermissionError("independent read-only observer required")
print(json.dumps(read_snapshot(file, sys.argv[1], sys.argv[2])))
"""
    )
    return json.loads(
        subprocess.check_output(
            [
                "container",
                "exec",
                "--user",
                OBSERVER,
                guest.name,
                *PYTHON,
                "-c",
                code,
                str(UUID(grant["proposal"])),
                str(UUID(grant["nonce"])),
            ],
            timeout=10,
        )
    )


def validate_snapshot(grant, snapshot, checkpoint):
    required = {key: grant[key] for key in (*SCOPE, "generation", "revision", "policy")}
    required.update(id=1, fault=1)
    if (
        grant["operation"] != "set_demo_fault"
        or grant["generation"] != 1
        or grant["current"] is not True
        or grant["desired"] is not False
        or snapshot["epoch"] < grant["expires_epoch"]
        or canonical(snapshot["state"]) != canonical(required)
        or snapshot["matching_receipts"] != 0
        or snapshot["total_receipts"] != 0
        or snapshot["database_sha256"] != checkpoint
    ):
        raise ValueError("expired pristine state and receipt absence unproven")


def capture(guest, proposal):
    proposal = str(UUID(proposal))
    registration = admitted(guest)
    signer = " ".join(guest.config["approver_public_key"].split()[:2])
    if signer != registration["signer"]:
        raise ValueError("signer differs from registered guest")
    directory = guest.directory
    if (directory / CONFIG).exists():
        raise ValueError("historical file journal required")
    journal = Journal(directory, registration)
    grant = journal.proposal(proposal)["grant"]
    raw = canonical(grant)
    signature = private_read(directory / (proposal + ".sig"))
    verify_signature(raw, signature, signer, directory)
    relevant = [
        r
        for r in journal.rows
        if proposal
        in (
            r["data"].get("proposal"),
            r["data"].get("grant", {}).get("proposal"),
            r["data"].get("receipt", {}).get("proposal"),
        )
    ]
    if [r["event"] for r in relevant] != ["PROPOSED", "APPROVED", "DISPATCH_INTENT"]:
        raise ValueError("a single unresolved approved intent is required")
    approved, intent = relevant[-2:]
    if (
        approved["data"]["digest"] != digest(raw)
        or approved["data"]["signature_sha256"] != digest(signature)
        or intent["data"]["digest"] != digest(raw)
        or intent["seq"] != approved["seq"] + 1
        or any(grant[k] != registration[k] for k in SCOPE)
        or not grant["approved_at"]
        <= approved["at_ns"] // 10**9
        <= intent["at_ns"] // 10**9
        < grant["expires_epoch"]
    ):
        raise ValueError("approval or dispatch-intent binding mismatch")
    snapshot = guest_snapshot(guest, grant)
    checkpoint = digest(private_read(directory / "stopped-state.sqlite3"))
    validate_snapshot(grant, snapshot, checkpoint)
    report = {
        "finding": "expired_grant_no_committed_effect",
        "resource_lock": "retained",
        "proposal": proposal,
        "nonce": grant["nonce"],
        "grant_sha256": digest(raw),
        "signature_sha256": digest(signature),
        "expires_epoch": grant["expires_epoch"],
        "intent_hash": intent["hash"],
        "journal_head": journal.rows[-1]["hash"],
        "enrollment_sha256": digest(private_read(directory / "enrollment.json")),
        "checkpoint_sha256": checkpoint,
        "observer": OBSERVER,
        "snapshot": snapshot,
    }
    result = canonical(report)
    path = directory / ("forensic-" + digest(result) + ".json")
    if path.exists():
        if result != private_read(path):
            raise ValueError("conflicting evidence file")
    else:
        create_file(path, result)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("proposal", type=UUID)
    args = parser.parse_args()
    guest = Guest(args.directory)
    os.umask(0o077)
    with (guest.directory / "review.lock").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        print(capture(guest, str(args.proposal)))


if __name__ == "__main__":
    main()
