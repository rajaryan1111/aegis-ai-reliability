"""Read-only evidence must distinguish absence from a late or in-flight effect."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from uuid import uuid4

import pytest

from research.experiments.p4 import reconcile_evidence as forensic
from research.experiments.p4 import target_store
from research.experiments.p4.live_admission import digest


@pytest.fixture
def setup_store(tmp_path, monkeypatch):
    tenant, target, incident = [uuid4() for _ in range(3)]
    database = tmp_path / "state.sqlite3"
    monkeypatch.setattr(target_store, "DATABASE", database)
    target_store.provision(tenant, target, incident)
    grant = {
        "tenant": str(tenant),
        "target": str(target),
        "incident": str(incident),
        "proposal": str(uuid4()),
        "nonce": str(uuid4()),
        "generation": 1,
        "revision": 1,
        "policy": 1,
        "current": True,
        "desired": False,
        "operation": "set_demo_fault",
        "expires_epoch": 1,
    }
    return database, grant, digest(database.read_bytes())


def test_requires_expiry_and_exact_restored_bytes(setup_store):
    file, grant, checkpoint = setup_store
    observed = forensic.read_snapshot(file, grant["proposal"], grant["nonce"])
    forensic.validate_snapshot(grant, observed, checkpoint)
    for change in (
        {"epoch": 0},
        {"matching_receipts": 1},
        {"total_receipts": 1},
        {"database_sha256": "0" * 64},
        {"state": dict(observed["state"], generation=2)},
        {"state": dict(observed["state"], tenant=str(uuid4()))},
    ):
        with pytest.raises(ValueError, match="unproven"):
            forensic.validate_snapshot(grant, dict(observed, **change), checkpoint)
    assert digest(file.read_bytes()) == checkpoint


@pytest.mark.parametrize("identity", ["nonce", "proposal"])
def test_finds_collision_even_when_other_identity_differs(setup_store, identity):
    file, grant, checkpoint = setup_store
    keyed = {"proposal": str(uuid4()), "nonce": str(uuid4())}
    keyed[identity] = grant[identity]
    with closing(sqlite3.connect(file)) as db, db:
        db.execute(
            "INSERT INTO receipt VALUES(?,?,'x','{}')",
            (keyed["proposal"], keyed["nonce"]),
        )
    observed = forensic.read_snapshot(file, grant["proposal"], grant["nonce"])
    assert observed["matching_receipts"] == 1
    with pytest.raises(ValueError, match="unproven"):
        forensic.validate_snapshot(grant, observed, checkpoint)


def test_refuses_concurrent_writer_before_its_first_effect(setup_store):
    file, grant, _ = setup_store
    worker = """
import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('BEGIN IMMEDIATE')
print('reserved', flush=True)
sys.stdin.readline()
db.rollback()
"""
    with subprocess.Popen(
        [sys.executable, "-I", "-c", worker, str(file)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as writer:
        assert writer.stdout and writer.stdin
        try:
            assert writer.stdout.readline() == b"reserved\n"
            with pytest.raises((PermissionError, BlockingIOError)):
                forensic.read_snapshot(file, grant["proposal"], grant["nonce"])
        finally:
            writer.stdin.close()


@pytest.mark.parametrize("damage", ["none", "intent", "signature", "unapproved"])
def test_capture_requires_original_signature_and_bound_intent(
    setup_store, tmp_path, monkeypatch, damage
):
    import json
    import time
    from types import SimpleNamespace

    file, grant, checkpoint = setup_store
    now = int(time.time())
    grant.update(approved_at=now - 2, expires_epoch=now + 298)
    proposal = grant["proposal"]
    # This key exists only in the disposable test directory.
    key = tmp_path / "disposable"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
    )
    signer = " ".join(key.with_suffix(".pub").read_text().split()[:2])
    signature = subprocess.check_output(
        [
            "ssh-keygen",
            "-Y",
            "sign",
            "-q",
            "-f",
            str(key),
            "-n",
            target_store.NAMESPACE,
        ],
        input=forensic.canonical(grant),
    )
    registration = {k: grant[k] for k in forensic.SCOPE}
    registration["signer"] = signer
    guest = SimpleNamespace(directory=tmp_path, config={"approver_public_key": signer})
    monkeypatch.setattr(forensic, "admitted", lambda _: registration)
    snapshot = forensic.read_snapshot(file, proposal, grant["nonce"])
    snapshot["epoch"] = grant["expires_epoch"]
    monkeypatch.setattr(forensic, "guest_snapshot", lambda *_: snapshot)
    forensic.create_file(tmp_path / "stopped-state.sqlite3", file.read_bytes())
    forensic.create_file(tmp_path / "enrollment.json", forensic.canonical(registration))
    signed_file = tmp_path / (proposal + ".sig")
    forensic.create_file(signed_file, signature if damage != "signature" else b"bad")
    # Legacy file-only schema captured before the transactional journal existed.
    signed_digest = digest(forensic.canonical(grant))
    events = [("PROPOSED", {"grant": grant})]
    if damage != "unapproved":
        events.append(
            (
                "APPROVED",
                {
                    "proposal": proposal,
                    "digest": signed_digest,
                    "signature_sha256": digest(signature),
                },
            )
        )
    events.append(
        (
            "DISPATCH_INTENT",
            {
                "proposal": proposal,
                "digest": signed_digest if damage != "intent" else "0" * 64,
            },
        )
    )
    head = "0" * 64
    lines = []
    for seq, (event, data) in enumerate(events, 1):
        body = {k: grant[k] for k in forensic.SCOPE}
        body.update(seq=seq, previous=head, at_ns=now * 10**9, event=event, data=data)
        head = digest(forensic.canonical(body))
        lines.append(forensic.canonical(dict(body, hash=head)) + b"\n")
    before = b"".join(lines)
    forensic.create_file(tmp_path / "audit.jsonl", before)
    if damage == "none":
        report = json.loads(forensic.capture(guest, proposal).read_bytes())
        assert report["checkpoint_sha256"] == checkpoint
        assert report["resource_lock"] == "retained"
        assert report["journal_head"] == head
    else:
        with pytest.raises((ValueError, subprocess.CalledProcessError)):
            forensic.capture(guest, proposal)
        assert not list(tmp_path.glob("forensic-*.json"))
    assert (tmp_path / "audit.jsonl").read_bytes() == before
