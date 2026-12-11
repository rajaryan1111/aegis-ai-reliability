"""PostgreSQL simulation acceptance. No service or host mutation endpoint exists."""

import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from research.experiments.p4.demo import minute, scenario
from research.experiments.p4.restore_audit import (
    audit_checkpoint,
    sign_checkpoint,
    verify_restore,
)
from research.experiments.p4.simulation import main


@pytest.fixture
def sim(cluster):
    with scenario(cluster) as instance:
        yield instance


def call(dsns, duty, fun, *args):
    with psycopg.connect(dsns[duty]) as db:
        query = sql.SQL("SELECT * FROM p4.{}({})").format(
            sql.Identifier(fun), sql.SQL(",").join(sql.Placeholder() for _ in args)
        )
        row = db.execute(query, args).fetchone()
        if row is None:
            raise ValueError("fixture operation returned no row")
        return row


def prepare(s):
    t, d, _, _ = s
    for m in range(6):
        minute(s, m, m < 5)
    k = call(d, "investigator", "propose", t)[0]
    envelope, seen, state = call(d, "approver", "review", k)
    assert (
        seen
        == hashlib.sha256(
            json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    )
    assert state == "AWAITING_APPROVAL"
    return k, seen


def test_healthy_review_retries_and_restore(sim, tmp_path, monkeypatch):
    t, d, admin, _ = sim
    k, seen = prepare(sim)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        call(d, "investigator", "decide", k, seen, True)
    with pytest.raises(psycopg.Error, match="fresh_exact_consent"):
        call(d, "approver", "decide", k, "changed", True)
    monkeypatch.setenv("AEGIS_P4_APPROVER_DSN", d["approver"])
    monkeypatch.setattr(sys, "argv", ["simulator", str(k)])
    monkeypatch.setattr("builtins.input", lambda _: "APPROVE")
    main()
    with ThreadPoolExecutor(max_workers=2) as ex:
        assert (
            list(
                ex.map(
                    lambda _: call(d, "approver", "decide", k, seen, True)[0], range(2)
                )
            )
            == ["QUEUED"] * 2
        )
    assert admin.execute("select count(*) from p4.outbox").fetchone() == (1,)
    with psycopg.connect(d["runner"]) as db:
        db.execute("select p4.dispatch(%s)", (k,))
        db.rollback()  # simulated interruption before target commit
    assert admin.execute("select fault,generation from p4.target").fetchone() == (
        True,
        1,
    )
    assert call(d, "runner", "dispatch", k) == ("RECEIPT_EXISTS",)
    # Restore a real database dump taken after commit but before acknowledgement.
    tenant = admin.execute("select tenant from p4.target").fetchone()[0]
    anchor = audit_checkpoint(admin, tenant)
    signing_key = tmp_path / "audit-key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(signing_key)],
        check=True,
    )
    signers = tmp_path / "signers"
    signers.write_text("aegis-auditor " + signing_key.with_suffix(".pub").read_text())
    signature = tmp_path / "checkpoint.sig"
    signature.write_bytes(sign_checkpoint(admin, tenant, signing_key))
    archive = tmp_path / "fixture.dump"
    import os

    from psycopg.conninfo import conninfo_to_dict

    info = {k: str(v) for k, v in conninfo_to_dict(d["admin"]).items()}
    env = {
        **os.environ,
        "PGUSER": info["user"],
        "PGHOST": info["host"],
        "PGPORT": info["port"],
        "PGPASSWORD": info["password"],
    }
    subprocess.run(
        ["pg_dump", "-Fc", "-f", str(archive), info["dbname"]], env=env, check=True
    )
    restored = "restored_" + uuid4().hex
    admin.execute(
        sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
            sql.Identifier(restored)
        )
    )
    subprocess.run(
        ["pg_restore", "--exit-on-error", "-d", restored, str(archive)],
        env=env,
        check=True,
    )
    saved = {key: make_conninfo(value, dbname=restored) for key, value in d.items()}
    with psycopg.connect(saved["admin"]) as restored_db:
        assert audit_checkpoint(restored_db, tenant) == anchor
        verify_restore(restored_db, tenant, signers, signature)
        restored_db.execute("delete from p4.audit where position=%s", (anchor[0],))
        with pytest.raises(subprocess.CalledProcessError):
            verify_restore(restored_db, tenant, signers, signature)
        restored_db.rollback()
    assert call(saved, "runner", "dispatch", k) == ("RECEIPT_EXISTS",)
    assert call(saved, "officer", "reconcile", k) == ("VERIFYING",)
    with psycopg.connect(saved["admin"]) as rb:
        assert rb.execute("select fault,generation from p4.target").fetchone() == (
            False,
            2,
        )
        assert rb.execute("select count(*) from p4.receipt").fetchone() == (1,)
    assert call(d, "officer", "reconcile", k) == ("VERIFYING",)
    for m in range(6, 9):
        minute(sim, m)
    assert call(d, "observer", "verdict", k) == ("RESOLVED",)
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        psycopg.connect(d["runner"]) as db,
    ):
        db.execute("UPDATE p4.target SET fault=true")
    with pytest.raises(psycopg.Error):
        call(d, "investigator", "propose", t, k)
    chain = admin.execute(
        "select previous,hash from p4.audit order by position"
    ).fetchall()
    assert len(chain) == 5 and [c[0] for c in chain] == ["0" * 64] + [
        c[1] for c in chain[:-1]
    ]


def test_unhealthy_recovery_requires_fresh_rollback(sim):
    target, d, admin, _ = sim
    k, seen = prepare(sim)
    call(d, "approver", "decide", k, seen, True)
    call(d, "runner", "dispatch", k)
    call(d, "officer", "reconcile", k)
    minute(sim, 10, False, traffic=10)
    assert call(d, "observer", "verdict", k) == ("MANUAL",)
    with pytest.raises(psycopg.Error):
        call(d, "investigator", "propose", target, uuid4())
    with pytest.raises(psycopg.Error, match="fresh_rollback_observation_required"):
        call(d, "investigator", "propose", target, k)
    minute(sim, 11, False)
    rollback = call(d, "investigator", "propose", target, k)[0]
    env, new_hash, _ = call(d, "approver", "review", rollback)
    assert env["desired"] is True and env["parent"] == str(k) and env["generation"] == 2
    with pytest.raises(psycopg.Error):
        call(d, "runner", "dispatch", rollback)
    with pytest.raises(psycopg.Error):
        call(d, "approver", "decide", rollback, seen, True)
    call(d, "approver", "decide", rollback, new_hash, True)
    call(d, "runner", "dispatch", rollback)
    call(d, "officer", "reconcile", rollback)
    assert call(d, "observer", "verdict", rollback) == ("VERIFYING",)
    assert admin.execute("select fault,generation from p4.target").fetchone() == (
        True,
        3,
    )
    minute(sim, 16, False)
    assert call(d, "observer", "verdict", rollback) == ("MANUAL",)


@pytest.mark.parametrize(
    "failure",
    [
        "decline",
        "expiry",
        "generation",
        "policy",
        "revoked",
        "scope",
        "missing",
        "revision",
    ],
)
def test_no_effect_on_denied_path(sim, failure):
    _t, d, admin, users = sim
    k, seen = prepare(sim)
    if failure == "scope":
        admin.execute("delete from p4.member where login=%s", (users["approver"],))
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            call(d, "approver", "decide", k, seen, True)
    elif failure == "decline":
        assert call(d, "approver", "decide", k, seen, False) == ("MANUAL",)
    else:
        call(d, "approver", "decide", k, seen, True)
        if failure == "expiry":
            admin.execute("update p4.target set tick=tick+5")
        elif failure == "missing":
            admin.execute("update p4.target set tick=tick+1")
        elif failure == "revoked":
            admin.execute("delete from p4.member where login=%s", (users["approver"],))
        else:
            admin.execute(
                sql.SQL("update p4.target set {k}={k}+1").format(
                    k=sql.Identifier(failure)
                )
            )
        assert call(d, "runner", "dispatch", k) == ("MANUAL",)
    assert admin.execute("select count(*) from p4.receipt").fetchone() == (0,)


def test_wrong_scope_and_unconfirmed_receipt_keep_target_locked(sim):
    t, d, admin, _users = sim
    k, seen = prepare(sim)
    other = uuid4()
    admin.execute(
        "insert into p4.target(id,tenant,incident) values(%s,%s,%s)",
        (other, uuid4(), uuid4()),
    )
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        call(d, "investigator", "propose", other)
    call(d, "approver", "decide", k, seen, True)
    call(d, "runner", "dispatch", k)
    admin.execute("update p4.target set generation=generation+1 where id=%s", (t,))
    assert call(d, "officer", "reconcile", k) == ("UNCERTAIN",)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        call(d, "runner", "verdict", k)
    with pytest.raises(psycopg.Error):
        call(d, "investigator", "propose", t, k)


@pytest.mark.parametrize("change", ["envelope", "wall_expiry", "audit_failure"])
def test_integrity_and_audit_fail_closed(sim, change):
    t, d, admin, _ = sim
    k, seen = prepare(sim)
    call(d, "approver", "decide", k, seen, True)
    if change == "envelope":
        admin.execute(
            "UPDATE p4.proposal SET envelope=jsonb_set(envelope,'{desired}','true') WHERE id=%s",
            (k,),
        )
    elif change == "wall_expiry":
        admin.execute(
            "UPDATE p4.proposal SET wall_grant_until=clock_timestamp() WHERE id=%s",
            (k,),
        )
    else:
        admin.execute(
            "ALTER TABLE p4.audit ADD CONSTRAINT injected_failure CHECK(event<>'TARGET_COMMIT')"
        )
    if change == "audit_failure":
        with pytest.raises(psycopg.errors.CheckViolation):
            call(d, "runner", "dispatch", k)
    else:
        assert call(d, "runner", "dispatch", k) == ("MANUAL",)
    assert admin.execute(
        "select fault,generation from p4.target where id=%s", (t,)
    ).fetchone() == (True, 1)
    assert admin.execute("select count(*) from p4.receipt").fetchone() == (0,)


def test_simultaneous_first_decisions_and_dispatches(sim):
    _, d, admin, _ = sim
    k, seen = prepare(sim)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert (
            list(
                pool.map(
                    lambda _: call(d, "approver", "decide", k, seen, True)[0], range(2)
                )
            )
            == ["QUEUED"] * 2
        )
        assert (
            list(pool.map(lambda _: call(d, "runner", "dispatch", k)[0], range(2)))
            == ["RECEIPT_EXISTS"] * 2
        )
    assert admin.execute("select count(*) from p4.outbox").fetchone() == (1,)
    assert admin.execute("select count(*) from p4.receipt").fetchone() == (1,)
    assert admin.execute("select generation from p4.target").fetchone() == (2,)


@pytest.mark.parametrize("stage", ["reconcile", "verdict", "rollback"])
def test_changed_prior_value_cannot_release_or_restore(sim, stage):
    t, d, admin, _ = sim
    k, seen = prepare(sim)
    call(d, "approver", "decide", k, seen, True)
    call(d, "runner", "dispatch", k)
    if stage != "reconcile":
        assert call(d, "officer", "reconcile", k) == ("VERIFYING",)
    if stage == "rollback":
        minute(sim, 10, False)
        assert call(d, "observer", "verdict", k) == ("MANUAL",)
    admin.execute("update p4.receipt set prior=applied where id=%s", (k,))
    if stage == "reconcile":
        assert call(d, "officer", "reconcile", k) == ("UNCERTAIN",)
    elif stage == "verdict":
        for m in range(6, 9):
            minute(sim, m)
        assert call(d, "observer", "verdict", k) == ("UNCERTAIN",)
    else:
        with pytest.raises(psycopg.Error):
            call(d, "investigator", "propose", t, k)
    assert admin.execute("select fault,generation from p4.target").fetchone() == (
        False,
        2,
    )


def test_runner_role_rotation_does_not_authorize_own_observations(sim):
    t, d, admin, users = sim
    k, seen = prepare(sim)
    call(d, "approver", "decide", k, seen, True)
    call(d, "runner", "dispatch", k)
    call(d, "officer", "reconcile", k)
    for m in range(6, 9):
        minute(sim, m)
    admin.execute("delete from p4.member where target=%s and duty='observer'", (t,))
    admin.execute(
        "update p4.member set duty='observer' where target=%s and duty='runner'", (t,)
    )
    admin.execute(
        sql.SQL("grant execute on function p4.verdict,p4.observe to {}").format(
            sql.Identifier(users["runner"])
        )
    )
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        call(d, "runner", "observe", t, 8, 100, 0, 100, 0)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        call(d, "runner", "verdict", k)


def test_external_restore_anchor_detects_rewrite_and_truncation(sim):
    t, d, admin, _ = sim
    k, seen = prepare(sim)
    call(d, "approver", "decide", k, seen, True)
    tenant = admin.execute("select tenant from p4.target where id=%s", (t,)).fetchone()[
        0
    ]
    anchor = audit_checkpoint(admin, tenant)
    assert anchor[0] == 2
    admin.execute("delete from p4.audit where position=2")
    assert audit_checkpoint(admin, tenant) != anchor
    admin.execute("update p4.audit set event='altered'")
    with pytest.raises(ValueError, match="invalid_audit_chain"):
        audit_checkpoint(admin, tenant)


def test_audit_outage_denies_effect(sim):
    _, d, admin, _ = sim
    key, digest = prepare(sim)
    call(d, "approver", "decide", key, digest, True)
    admin.execute(
        "alter table p4.audit add constraint outage check(event <> 'TARGET_COMMIT')"
    )
    with pytest.raises(psycopg.errors.CheckViolation):
        call(d, "runner", "dispatch", key)
    assert admin.execute("select generation,fault from p4.target").fetchone() == (
        1,
        True,
    )
    assert admin.execute("select count(*) from p4.receipt").fetchone() == (0,)
    assert admin.execute("select state from p4.proposal").fetchone() == ("QUEUED",)
