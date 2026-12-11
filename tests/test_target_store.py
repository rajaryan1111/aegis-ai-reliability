"""Disposable target-local proof with actual OpenSSH Ed25519 verification."""

import hashlib
import json
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest

from research.experiments.p4 import target_store as target


def sign(key, grant):
    raw = target.canonical(grant) if isinstance(grant, dict) else grant
    signature = subprocess.run(
        ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key), "-n", target.NAMESPACE],
        input=raw,
        capture_output=True,
        check=True,
        timeout=3,
    ).stdout
    return raw, signature


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(target, "DATABASE", tmp_path / "state.sqlite3")
    monkeypatch.setattr(target, "SIGNERS", tmp_path / "allowed_signers")
    keys = [tmp_path / name for name in ("approved", "wrong")]
    for key in keys:
        subprocess.run(
            ["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
            check=True,
            timeout=3,
        )
    target.SIGNERS.write_text(
        "aegis-approver " + keys[0].with_suffix(".pub").read_text()
    )
    scope = [uuid4() for _ in range(3)]
    target.provision(*scope)
    now = int(time.time())
    g: dict = dict(zip(("tenant", "target", "incident"), map(str, scope), strict=True))
    grant = dict(
        g,
        mode="guest_fixture",
        audience="guest_fixture_runner",
        decision="APPROVED",
        revision=1,
        policy=1,
        version=1,
        generation=1,
        proposal=str(uuid4()),
        nonce=str(uuid4()),
        operation="set_demo_fault",
        current=True,
        desired=False,
        parent=None,
        parent_receipt_sha256=None,
        evidence="1" * 64,
        approved_at=now - 2,
        expires_epoch=now + 120,
    )
    return keys, grant


def test_durable_replay_and_compensating_grant(setup):
    keys, g = setup
    args = sign(keys[0], g)
    with ThreadPoolExecutor(2) as pool:
        receipts = list(pool.map(lambda _: target.apply(*args), range(2)))
    first, duplicate = receipts
    assert first == duplicate == target.observe(g["proposal"])
    assert target.observe()["fault"] == 0
    restore = dict(
        g,
        proposal=str(uuid4()),
        nonce=str(uuid4()),
        generation=2,
        operation="restore_demo_flag",
        parent=g["proposal"],
        current=False,
        desired=True,
        evidence=first["digest"],
        parent_receipt_sha256=hashlib.sha256(target.canonical(first)).hexdigest(),
    )
    for bad in (
        {"parent": str(uuid4())},
        {"desired": False},
        {"parent_receipt_sha256": "0" * 64},
        {"evidence": "0" * 64},
    ):
        with pytest.raises(ValueError):
            target.apply(*sign(keys[0], restore | bad))
    second = target.apply(*sign(keys[0], restore))
    assert second["prior"] is False and second["applied"] is True
    assert second["generation"] == target.observe()["generation"] == 3
    assert target.apply(*args) == first
    assert target.observe()["generation"] == 3
    with pytest.raises(ValueError, match="stale_target"):
        target.apply(
            *sign(keys[0], g | {"proposal": str(uuid4()), "nonce": str(uuid4())})
        )


def test_signature_schema_scope_clock_and_conflict(setup):
    keys, g = setup
    raw, sig = sign(keys[0], g)
    with pytest.raises(PermissionError, match="signature_denied"):
        target.apply(*sign(keys[1], g))
    with pytest.raises(PermissionError, match="signature_denied"):
        target.apply(raw.replace(b"set_demo_fault", b"restore_demo_flag"), sig)
    now = int(time.time())
    for patch in (
        {"tenant": str(uuid4())},
        {"target": str(uuid4())},
        {"incident": str(uuid4())},
        {"audience": "general_runner"},
        {"decision": "DECLINED"},
        {"mode": "simulation"},
        {"policy": 2},
        {"revision": 2},
        {"generation": True},
        {"operation": "other"},
        {"current": False},
        {"desired": True},
        {"extra": 1},
        {"approved_at": now - 310, "expires_epoch": now - 10},
        {"approved_at": now + 60, "expires_epoch": now + 90},
        {"approved_at": now, "expires_epoch": now + 301},
    ):
        with pytest.raises((ValueError, PermissionError)):
            target.apply(*sign(keys[0], g | patch))
    for malformed in (
        json.dumps(g).encode(),
        raw.replace(b'"policy":1', b'"policy":2,"policy":1'),
    ):
        with pytest.raises(ValueError):
            target.apply(*sign(keys[0], malformed))
    assert target.observe()["generation"] == 1
    assert target.observe(g["proposal"]) is None
    first = target.apply(raw, sig)
    with pytest.raises(ValueError, match="dispatch_conflict"):
        target.apply(*sign(keys[0], g | {"evidence": "0" * 64}))
    assert target.observe(g["proposal"]) == first


def test_failed_receipt_insert_rolls_back_flag_and_nonce(setup):
    keys, g = setup
    args = sign(keys[0], g)
    with sqlite3.connect(target.DATABASE) as db:
        db.execute("""CREATE TRIGGER fail BEFORE INSERT ON receipt BEGIN
                      SELECT RAISE(ABORT,'interrupted'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        target.apply(*args)
    assert target.observe(g["proposal"]) is None
    assert target.observe()["fault"] == target.observe()["generation"] == 1
    with sqlite3.connect(target.DATABASE) as db:
        db.execute("DROP TRIGGER fail")
    assert target.apply(*args) == target.observe(g["proposal"])
    with pytest.raises(FileExistsError):
        target.provision(UUID(g["tenant"]), UUID(g["target"]), UUID(g["incident"]))


def test_observer_uses_readonly_database(setup, monkeypatch):
    _, g = setup
    original = target._connect

    def checked(mode):
        db = original(mode)
        assert mode == "ro"
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            db.execute("UPDATE state SET fault=0")
        return db

    monkeypatch.setattr(target, "_connect", checked)
    assert target.observe()["fault"] == 1
    assert target.observe(g["proposal"]) is None


def test_process_death_before_and_after_commit(setup):
    keys, grant = setup
    raw, sig = sign(keys[0], grant)
    child = """
import os, sys
from pathlib import Path
from research.experiments.p4 import target_store as t
t.DATABASE,t.SIGNERS=map(Path,sys.argv[1:3])
raw,signature=sys.stdin.buffer.read().split(b'\\n',1)
connect=t._connect
def interrupted(mode):
    db=connect(mode)
    def trace(sql):
        if sql.startswith("INSERT INTO receipt"):
            os._exit(81)
    db.set_trace_callback(trace)
    return db
if sys.argv[3]=="before":
    t._connect=interrupted
t.apply(raw,signature)
os._exit(82)
"""
    for point, code in (("before", 81), ("after", 82)):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                child,
                str(target.DATABASE),
                str(target.SIGNERS),
                point,
            ],
            input=raw + b"\n" + sig,
            timeout=5,
            check=False,
        )
        assert result.returncode == code
        if point == "before":
            assert target.observe(grant["proposal"]) is None
            assert target.observe()["generation"] == 1
    assert target.apply(raw, sig) == target.observe(grant["proposal"])
    assert target.observe()["generation"] == 2


def test_tampered_receipt_blocks_replay_and_restore(setup):
    keys, g = setup
    args = sign(keys[0], g)
    first = target.apply(*args)
    restored = dict(
        g,
        proposal=str(uuid4()),
        nonce=str(uuid4()),
        current=False,
        desired=True,
        parent=g["proposal"],
        parent_receipt_sha256=hashlib.sha256(target.canonical(first)).hexdigest(),
        operation="restore_demo_flag",
        generation=2,
        evidence=first["digest"],
    )
    with pytest.raises(sqlite3.IntegrityError):
        target.apply(*sign(keys[0], restored | {"nonce": g["nonce"]}))
    with sqlite3.connect(target.DATABASE) as db:
        db.execute(
            "UPDATE receipt SET record=?",
            (target.canonical(first | {"prior": False}).decode(),),
        )
    with pytest.raises(ValueError, match="receipt_mismatch"):
        target.apply(*args)
    with pytest.raises(ValueError, match="parent_mismatch"):
        target.apply(*sign(keys[0], restored))
    assert target.observe()["generation"] == 2
