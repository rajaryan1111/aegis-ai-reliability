"""Offline guest fixture. Trust the operator-provisioned signer list and the target's clock.

The approval authority retains its private Ed25519 key outside the guest. Provision its
public key as the sole "aegis-approver" entry in the root-owned read-only signer list.
Only the target identity may write the SQLite directory or database. Give the
separate observer OS identity directory traversal and read-only database access.
The authority signs only after the existing scoped approval and dispatch checks.
This module has no signing, network, or infrastructure operation.
"""

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from typing import overload
from uuid import UUID

DATABASE = Path("/var/lib/aegis-target/state.sqlite3")
SIGNERS = Path("/etc/aegis-target/allowed_signers")
NAMESPACE = "aegis-guest-dispatch-v1"
_FIELDS = {
    "mode",
    "audience",
    "decision",
    "tenant",
    "target",
    "incident",
    "revision",
    "policy",
    "proposal",
    "nonce",
    "version",
    "operation",
    "current",
    "desired",
    "generation",
    "evidence",
    "parent",
    "parent_receipt_sha256",
    "approved_at",
    "expires_epoch",
}


def canonical(value: object) -> bytes:
    return json.dumps(
        value, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()


def _uuid(value: object) -> bool:
    return (
        isinstance(value, str)
        and re.fullmatch(r"[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}", value)
        is not None
    )


def _connect(mode: str) -> sqlite3.Connection:
    db = sqlite3.connect(DATABASE.as_uri() + "?mode=" + mode, uri=True, timeout=2)
    db.row_factory = sqlite3.Row
    return db


def provision(tenant: UUID, target: UUID, incident: UUID) -> None:
    """Operator-only setup in a pre-existing dedicated directory, initially faulted."""
    fd = os.open(DATABASE, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o640)
    os.close(fd)
    with closing(_connect("rw")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1), tenant TEXT, target TEXT,
            incident TEXT, revision INTEGER, policy INTEGER, generation INTEGER, fault INTEGER)"""
        )
        db.execute(
            "INSERT INTO state VALUES(1,?,?,?,1,1,1,1)",
            tuple(map(str, (tenant, target, incident))),
        )
        db.execute(
            """CREATE TABLE receipt(proposal TEXT PRIMARY KEY, nonce TEXT UNIQUE NOT NULL,
            digest TEXT NOT NULL, record TEXT NOT NULL)"""
        )


def _approved(raw: bytes, signature: bytes) -> dict:
    if not (0 < len(raw) <= 4096 and 0 < len(signature) <= 2048):
        raise ValueError("packet_size")
    with tempfile.NamedTemporaryFile() as sig:
        sig.write(signature)
        sig.flush()
        verdict = subprocess.run(
            [
                "/usr/bin/ssh-keygen",
                "-Y",
                "verify",
                "-f",
                str(SIGNERS),
                "-I",
                "aegis-approver",
                "-n",
                NAMESPACE,
                "-s",
                sig.name,
            ],
            input=raw,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
            check=False,
        )
    if verdict.returncode:
        raise PermissionError("signature_denied")
    g = json.loads(raw)
    if not isinstance(g, dict) or set(g) != _FIELDS or canonical(g) != raw:
        raise ValueError("invalid_envelope")
    if (
        (g["mode"], g["audience"], g["decision"])
        != ("guest_fixture", "guest_fixture_runner", "APPROVED")
        or any(
            not _uuid(g[k])
            for k in ("tenant", "target", "incident", "proposal", "nonce")
        )
        or any(
            type(g[k]) is not int or not 0 < g[k] <= 2**53 - 1
            for k in (
                "revision",
                "policy",
                "generation",
                "approved_at",
                "expires_epoch",
                "version",
            )
        )
        or g["version"] != 1
        or type(g["current"]) is not bool
        or type(g["desired"]) is not bool
        or not isinstance(g["evidence"], str)
        or not re.fullmatch("[0-9a-f]{64}", g["evidence"])
        or not 0 < g["expires_epoch"] - g["approved_at"] <= 300
    ):
        raise ValueError("invalid_envelope")
    if g["operation"] == "set_demo_fault":
        if (g["current"], g["desired"], g["parent"], g["parent_receipt_sha256"]) != (
            True,
            False,
            None,
            None,
        ):
            raise ValueError("invalid_action")
    elif g["operation"] == "restore_demo_flag":
        if not (
            _uuid(g["parent"])
            and isinstance(g["parent_receipt_sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", g["parent_receipt_sha256"])
            and not g["current"]
            and g["desired"]
        ):
            raise ValueError("invalid_restore")
    else:
        raise ValueError("unknown_operation")
    return g


def apply(raw: bytes, signature: bytes) -> dict:
    g = _approved(raw, signature)
    digest = hashlib.sha256(raw).hexdigest()
    with closing(_connect("rw")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        state = db.execute("SELECT * FROM state WHERE id=1").fetchone()
        if not state or any(
            g[k] != state[k]
            for k in ("tenant", "target", "incident", "revision", "policy")
        ):
            raise PermissionError("scope_denied")
        receipt = {
            k: g[k]
            for k in ("tenant", "target", "incident", "proposal", "operation", "parent")
        }
        receipt.update(
            digest=digest,
            prior=g["current"],
            applied=g["desired"],
            generation=g["generation"] + 1,
        )
        existing = db.execute(
            "SELECT digest,record FROM receipt WHERE proposal=?", (g["proposal"],)
        ).fetchone()
        if existing:
            if existing["digest"] != digest:
                raise ValueError("dispatch_conflict")
            saved = json.loads(existing["record"])
            if not isinstance(saved, dict) or type(saved.get("applied_at")) is not int:
                raise ValueError("receipt_mismatch")
            receipt["applied_at"] = saved["applied_at"]
            if (
                canonical(receipt).decode() != existing["record"]
                or not g["approved_at"] <= receipt["applied_at"] < g["expires_epoch"]
            ):
                raise ValueError("receipt_mismatch")
            return receipt
        now = int(time.time())
        if not g["approved_at"] <= now < g["expires_epoch"]:
            raise PermissionError("grant_expired_or_future")
        if (state["generation"], bool(state["fault"])) != (
            g["generation"],
            g["current"],
        ):
            raise ValueError("stale_target")
        # A fresh fixture admits at most 512 recovery and compensation pairs.
        if state["generation"] > 1024:
            raise ValueError("fixture_capacity")
        if g["parent"]:
            row = db.execute(
                "SELECT digest,record FROM receipt WHERE proposal=?", (g["parent"],)
            ).fetchone()
            if (
                not row
                or row["digest"] != g["evidence"]
                or hashlib.sha256(row["record"].encode()).hexdigest()
                != g["parent_receipt_sha256"]
            ):
                raise ValueError("parent_mismatch")
            parent = json.loads(row["record"])
            if (
                parent["operation"],
                parent["generation"],
                parent["prior"],
                parent["applied"],
            ) != ("set_demo_fault", state["generation"], g["desired"], g["current"]):
                raise ValueError("parent_mismatch")
        receipt["applied_at"] = now
        db.execute(
            "UPDATE state SET fault=?, generation=? WHERE id=1",
            (g["desired"], receipt["generation"]),
        )
        db.execute(
            "INSERT INTO receipt VALUES(?,?,?,?)",
            (g["proposal"], g["nonce"], digest, canonical(receipt).decode()),
        )
    return receipt


@overload
def observe(proposal: None = None) -> dict: ...


@overload
def observe(proposal: str) -> dict | None: ...


def observe(proposal: str | None = None) -> dict | None:
    """Read the current flag or a durable receipt via a read-only SQLite connection."""
    with closing(_connect("ro")) as db:
        if proposal is None:
            return dict(
                db.execute(
                    "SELECT tenant,target,incident,generation,fault FROM state WHERE id=1"
                ).fetchone()
            )
        if not _uuid(proposal):
            raise ValueError("invalid_proposal")
        row = db.execute(
            "SELECT record FROM receipt WHERE proposal=?", (proposal,)
        ).fetchone()
        return json.loads(row["record"]) if row else None


def main() -> None:
    args = sys.argv[1:]
    if args == ["dispatch"]:
        # One canonical JSON line followed by its detached armored SSH signature.
        packet = sys.stdin.buffer.read(6146)
        raw, _, signature = packet.partition(b"\n")
        result = apply(raw, signature)
    elif args[:1] == ["observe"] and len(args) <= 2:
        result = observe(args[1] if len(args) == 2 else None)
    else:
        raise SystemExit("usage: target_store dispatch | observe [proposal]")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
