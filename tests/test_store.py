"""PostgreSQL contract tests use separate authenticated non-owner sessions."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest

from aegis.ingestion import ingest_registered
from aegis.store import FoundationStore, ImportConflict, ScopeDenied

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def prepared(tenant: int, root: Path):
    owned = FIXTURES / "owned"
    return ingest_registered(
        (owned / "manifest.json").read_bytes(),
        (owned / "telemetry.json").read_bytes(),
        store_root=root,
        tenant_id=UUID(int=tenant),
    )


def test_t01_concurrent_publication_conflicting_revision_and_hashes(db_roles, tmp_path):
    store = FoundationStore(db_roles["a_ingestor"])
    case = prepared(1, tmp_path)
    with ThreadPoolExecutor(4) as pool:
        receipts = list(pool.map(lambda _: store.ingest(case), range(8)))
    assert sum(not r["replayed"] for r in receipts) == 1
    assert len({(r["case_id"], r["job_id"]) for r in receipts}) == 1
    identifier = receipts[0]["case_id"]
    with pytest.raises(ImportConflict):
        store.ingest(replace(case, source_sha256="b" * 64))
    output = FoundationStore(db_roles["a_reader"]).get_case(identifier)
    assert output is not None
    assert output["manifest_sha256"] == case.manifest_sha256
    assert output["observation_sha256"] == case.observation_sha256
    assert (
        output["partition_sha256"]
        == hashlib.sha256((tmp_path / case.partition_path).read_bytes()).hexdigest()
    )
    assert output["snapshot"] == case.snapshot and output["state"] == "ready"
    assert "partition_path" not in output and "manifest" not in output
    with psycopg.connect(db_roles["admin"]) as db:
        counts = db.execute("""SELECT (SELECT count(*) FROM aegis.case_manifest),
                (SELECT count(*) FROM aegis.job),(SELECT count(*) FROM aegis.audit_event)""").fetchone()
        assert counts == (1, 1, 1)


def test_reads_stay_bound_to_scope_after_login_reassignment(db_roles, tmp_path):
    reader = FoundationStore(db_roles["a_reader"])
    original_scope = reader.registration()
    case = prepared(2, tmp_path)
    receipt = FoundationStore(db_roles["b_ingestor"]).ingest(case)
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.principal_scope SET tenant_id=%s WHERE login_name='a_reader'",
            (case.tenant_id,),
        )
    assert reader.get_case(receipt["case_id"], scope=original_scope) is None
    assert reader.get_job(receipt["job_id"], scope=original_scope) is None
    assert reader.get_case(receipt["case_id"], scope=reader.registration())


@pytest.mark.parametrize(
    ("tenant", "other", "number", "other_number"), [("a", "b", 1, 2), ("b", "a", 2, 1)]
)
def test_t09_true_reader_writer_and_evaluator_boundaries(
    db_roles, tmp_path, tenant, other, number, other_number
):
    own = prepared(number, tmp_path)
    foreign = prepared(other_number, tmp_path)
    writer = FoundationStore(db_roles[f"{tenant}_ingestor"])
    reader = FoundationStore(db_roles[f"{tenant}_reader"])
    evaluator = FoundationStore(db_roles[f"{tenant}_evaluator"])
    res = writer.ingest(own)
    other_res = FoundationStore(db_roles[f"{other}_ingestor"]).ingest(foreign)
    assert writer.registration() == (own.tenant_id, own.resource_id, own.source_id)
    assert writer.can_ingest() and not reader.can_ingest()
    assert reader.get_case(res["case_id"]) and reader.get_job(res["job_id"])
    assert reader.get_case(other_res["case_id"]) is None
    assert reader.get_job(other_res["job_id"]) is None
    with pytest.raises(ScopeDenied):
        writer.ingest(foreign)
    with pytest.raises(ScopeDenied):
        writer.ingest(replace(own, resource_id=uuid4()))
    with pytest.raises(ScopeDenied):
        writer.ingest(replace(own, source_id=uuid4()))
    with pytest.raises(ScopeDenied):
        reader.ingest(own)
    truth = json.loads((FIXTURES / "evaluation" / "labels.json").read_bytes())
    evaluator.seal_label(res["case_id"], truth)
    evaluator.seal_label(res["case_id"], truth)
    assert evaluator.get_label(res["case_id"]) == truth
    assert evaluator.get_label(other_res["case_id"]) is None
    with pytest.raises(ScopeDenied):
        evaluator.seal_label(other_res["case_id"], truth)
    with pytest.raises(ImportConflict):
        evaluator.seal_label(res["case_id"], {**truth, "fault": "other"})
    with pytest.raises(ScopeDenied):
        writer.get_label(res["case_id"])
    with pytest.raises(ScopeDenied):
        evaluator.get_case(res["case_id"])
    for name in ("unmapped", "admin"):
        with pytest.raises(ScopeDenied):
            FoundationStore(db_roles[name]).scope()

    for authority in ("reader", "ingestor", "evaluator"):
        with psycopg.connect(db_roles[f"{tenant}_{authority}"], autocommit=True) as db:
            assert db.execute(
                """SELECT current_user=session_user AND NOT (rolsuper OR rolbypassrls OR rolcreaterole)
                   AND NOT pg_has_role(current_user, 'aegis_owner', 'MEMBER')
                   FROM pg_roles WHERE rolname=current_user"""
            ).fetchone() == (True,)
            # These arbitrary application settings must have no influence on PostgreSQL authorization.
            db.execute(
                "SELECT set_config('app.tenant_id',%s,false)", (str(foreign.tenant_id),)
            )
            db.execute(
                "SELECT set_config('aegis.tenant_id',%s,false)",
                (str(foreign.tenant_id),),
            )
            assert db.execute(
                "SELECT tenant_id FROM aegis.identity_scope()"
            ).fetchone() == (own.tenant_id,)
            if authority == "evaluator":
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    db.execute("SELECT case_id FROM aegis.case_manifest")
            else:
                assert db.execute(
                    "SELECT case_id FROM aegis.case_manifest"
                ).fetchall() == [(res["case_id"],)]
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    db.execute("SELECT label FROM aegis.sealed_label")
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.execute(
                    "UPDATE aegis.case_manifest SET revision=42 WHERE case_id=%s",
                    (other_res["case_id"],),
                )
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.execute(
                    "UPDATE aegis.principal_scope SET tenant_id=%s WHERE login_name=session_user",
                    (foreign.tenant_id,),
                )
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.execute("SET ROLE aegis_owner")
    with psycopg.connect(db_roles[f"{tenant}_reader"]) as db:
        assert db.execute(
            "SELECT distinct tenant_id FROM aegis.audit_event"
        ).fetchall() == [(own.tenant_id,)]


def test_t14_failed_audit_rolls_back_state_and_successful_chain(db_roles, tmp_path):
    case = prepared(1, tmp_path)
    writer = FoundationStore(db_roles["a_ingestor"])
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("""ALTER TABLE aegis.audit_event ADD CONSTRAINT simulated_audit_failure
                   CHECK (name <> 'case.ready')""")
    with pytest.raises(psycopg.errors.CheckViolation):
        writer.ingest(case)
    with psycopg.connect(db_roles["admin"]) as db:
        assert (
            db.execute("""SELECT (SELECT count(*) FROM aegis.case_manifest),
                   (SELECT count(*) FROM aegis.job),(SELECT count(*) FROM aegis.audit_head)""").fetchone()
            == (0, 0, 0)
        )
        db.execute(
            "ALTER TABLE aegis.audit_event DROP CONSTRAINT simulated_audit_failure"
        )
    first = writer.ingest(case)
    evaluator = FoundationStore(db_roles["a_evaluator"])
    evaluator.seal_label(
        first["case_id"],
        json.loads((FIXTURES / "evaluation" / "labels.json").read_bytes()),
    )
    with psycopg.connect(db_roles["a_reader"], autocommit=True) as db:
        events = db.execute("""SELECT sequence,name,previous_digest,digest,
             encode(sha256(convert_to(jsonb_build_array(previous_digest,sequence,tenant_id,resource_id,
             source_id,case_id,name,actor,extract(epoch FROM created_at))::text,'UTF8')),'hex')
             FROM aegis.audit_event ORDER BY sequence""").fetchall()
        assert [(r[0], r[1]) for r in events] == [
            (1, "case.ready"),
            (2, "label.sealed"),
        ]
        assert events[0][2] == "0" * 64 and events[0][3] == events[1][2]
        assert all(row[3] == row[4] for row in events)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("DELETE FROM aegis.audit_event")


@pytest.mark.parametrize(("own", "other", "number"), [("a", "b", 1), ("b", "a", 2)])
def test_t03_scoped_incident_and_concurrent_replay(
    db_roles, tmp_path, own, other, number
):
    from aegis.replay import replay

    writer = FoundationStore(db_roles[own + "_ingestor"])
    reader = FoundationStore(db_roles[own + "_reader"])
    foreign = FoundationStore(db_roles[other + "_ingestor"])
    case = prepared(number, tmp_path)
    key = writer.ingest(case)["case_id"]
    with pytest.raises(ScopeDenied):
        replay(foreign, key, tmp_path)
    with pytest.raises(ScopeDenied):
        replay(reader, key, tmp_path)
    with ThreadPoolExecutor(3) as pool:
        ids = list(pool.map(lambda _: replay(writer, key, tmp_path), range(5)))
    assert len(set(ids)) == 1 and ids[0] is not None
    incident = reader.get_incident(ids[0])
    assert incident and incident["case_id"] == key and incident["service"] == "svc-02"
    assert incident["cutoff"].isoformat() == "2026-12-01T00:01:15+00:00"
    assert incident["sample_count"] == 4 and incident["latency_ms"] > 70
    with pytest.raises(ImportConflict):
        writer.open_incident(key, incident["cutoff"], "svc-02", 999.0, 4)
    assert foreign.get_incident(ids[0]) is None
    with psycopg.connect(db_roles[other + "_ingestor"], autocommit=True) as db:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(
                "SELECT aegis.open_incident(%s,%s,%s,%s,%s)",
                (key, incident["cutoff"], "svc-02", 80.0, 4),
            )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("DELETE FROM aegis.incident")
    with psycopg.connect(db_roles[own + "_reader"]) as db:
        assert db.execute(
            "SELECT name FROM aegis.audit_event ORDER BY sequence"
        ).fetchall() == [("case.ready",), ("incident.opened",)]
    (tmp_path / case.partition_path).write_bytes(b"changed")
    with pytest.raises(ValueError, match="partition_integrity"):
        replay(writer, key, tmp_path)


def test_t03_incident_rolls_back_when_audit_fails(db_roles, tmp_path):
    from aegis.replay import replay

    writer = FoundationStore(db_roles["a_ingestor"])
    key = writer.ingest(prepared(1, tmp_path))["case_id"]
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("ALTER TABLE aegis.audit_event ADD CHECK(name <> 'incident.opened')")
    with pytest.raises(psycopg.errors.CheckViolation):
        replay(writer, key, tmp_path)
    with psycopg.connect(db_roles["a_reader"]) as db:
        assert db.execute("SELECT count(*) FROM aegis.incident").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM aegis.audit_event").fetchone() == (1,)


def test_t03_quiet_case_and_repeat_migration(db_roles, tmp_path):
    from aegis.lab import migrate_incidents
    from aegis.replay import replay

    owned = FIXTURES / "owned"
    telemetry = json.loads((owned / "telemetry.json").read_bytes())
    for row in telemetry["observations"]:
        if row["metric"] == "latency":
            row["value"] = 70.0
    data = json.dumps(telemetry).encode()
    manifest = json.loads((owned / "manifest.json").read_bytes())
    manifest.update(
        source_sha256=hashlib.sha256(data).hexdigest(), source_bytes=len(data)
    )
    case = ingest_registered(
        json.dumps(manifest).encode(), data, tenant_id=UUID(int=1), store_root=tmp_path
    )
    store = FoundationStore(db_roles["a_ingestor"])
    key = store.ingest(case)["case_id"]
    with psycopg.connect(db_roles["admin"]) as db:
        migrate_incidents(db)
    assert replay(store, key, tmp_path) is None
    with psycopg.connect(db_roles["a_reader"]) as db:
        assert db.execute("SELECT count(*) FROM aegis.incident").fetchone() == (0,)
        assert db.execute("SELECT name FROM aegis.audit_event").fetchall() == [
            ("case.ready",)
        ]


@pytest.mark.parametrize(
    ("scenario", "observed", "expected"),
    [
        ("late", 0, 10),
        ("missing_service", 5, 10),
        ("one_gap", 9, 10),
        ("short", 0, 0),
        ("quiet", 10, 10),
        ("breach_with_gap", 5, 10),
    ],
)
def test_causal_replay_verdict_requires_observed_latency(
    db_roles, tmp_path, monkeypatch, capsys, scenario, observed, expected
):
    import sys

    from test_ingestion import altered, prepare

    from aegis import lab
    from aegis import replay as replay_module

    def change_manifest(m):
        if scenario == "short":
            m["window_end"] = "2026-12-01T00:00:45Z"

    def change_telemetry(t):
        if scenario == "short":
            t["observations"] = [
                r for r in t["observations"] if r["event_time"] < "2026-12-01T00:00:45Z"
            ]
        for row in t["observations"]:
            if row["metric"] != "latency":
                continue
            if scenario == "late":
                row["arrived_at"] = "2026-12-01T00:05:00Z"
            elif (
                scenario in ("missing_service", "breach_with_gap")
                and row["stream"] == "stream-01"
            ):
                row["value"] = None
            elif scenario != "breach_with_gap":
                row["value"] = 70.0
                if (
                    scenario == "one_gap"
                    and row["stream"] == "stream-01"
                    and row["event_time"] < "2026-12-01T00:01:00Z"
                ):
                    row["arrived_at"] = "2026-12-01T00:01:01Z"

    case = prepare(
        tmp_path / "partitions",
        altered(change_manifest, change_telemetry),
        tenant=UUID(int=1),
    )
    key = FoundationStore(db_roles["a_ingestor"]).ingest(case)["case_id"]
    monkeypatch.setattr(lab, "STATE", tmp_path)
    monkeypatch.setattr(lab, "connections", lambda state: db_roles)
    monkeypatch.setattr(sys, "argv", ["aegis.replay", "--tenant", "a", str(key)])
    if scenario in ("quiet", "breach_with_gap"):
        replay_module.main()
        result = capsys.readouterr()
        assert not result.err
        if scenario == "quiet":
            assert result.out.strip() == "quiet"
        else:
            assert FoundationStore(db_roles["a_reader"]).get_incident(
                UUID(result.out.strip())
            )
    else:
        with pytest.raises(SystemExit) as stopped:
            replay_module.main()
        result = capsys.readouterr()
        assert stopped.value.code == 2 and result.out == ""
        assert (
            f"{observed}/{expected}" in result.err
            and "insufficient" in result.err.lower()
        )
    with psycopg.connect(db_roles["a_reader"]) as db:
        count = int(scenario == "breach_with_gap")
        assert db.execute("SELECT count(*) FROM aegis.incident").fetchone() == (count,)
        assert db.execute(
            "SELECT count(*) FROM aegis.audit_event WHERE name='incident.opened'"
        ).fetchone() == (count,)


def test_archival_case_requires_explicit_read_only_replay(
    db_roles, tmp_path, monkeypatch, capsys
):
    import sys
    from datetime import datetime

    from test_ingestion import altered, prepare

    from aegis import lab
    from aegis import replay as replay_module

    def without_arrivals(telemetry):
        for observation in telemetry["observations"]:
            observation["arrived_at"] = None

    root = tmp_path / "partitions"
    case = prepare(
        root,
        altered(
            lambda m: m.update(availability_basis="event_time_only"), without_arrivals
        ),
        tenant=UUID(int=1),
    )
    writer = FoundationStore(db_roles["a_ingestor"])
    key = writer.ingest(case)["case_id"]
    with pytest.raises(ValueError, match="archival_replay_required"):
        replay_module.replay(writer, key, root)
    with pytest.raises(ScopeDenied):
        replay_module.archival_replay(FoundationStore(db_roles["b_reader"]), key, root)
    reader = FoundationStore(db_roles["a_reader"])
    report = replay_module.archival_replay(reader, key, root)
    assert report["availability_basis"] == "event_time_only"
    assert report["observation_sha256"] == case.observation_sha256
    assert report["windows"] == 5 and report["observed_latency_service_windows"] == 10
    assert len(report["breaches"]) == 1
    assert report["breaches"][0]["window_end"] == "2026-12-01T00:01:15+00:00"
    with (
        psycopg.connect(db_roles["a_ingestor"]) as db,
        pytest.raises(psycopg.errors.CheckViolation),
    ):
        db.execute(
            "SELECT aegis.open_incident(%s,%s,'svc-02',85,4)",
            (key, datetime.fromisoformat(report["breaches"][0]["window_end"])),
        )
    with psycopg.connect(db_roles["admin"]) as db:
        assert db.execute("SELECT count(*) FROM aegis.incident").fetchone() == (0,)
        assert db.execute(
            "SELECT count(*) FROM aegis.audit_event WHERE name='incident.opened'"
        ).fetchone() == (0,)
    monkeypatch.setattr(lab, "STATE", tmp_path)
    monkeypatch.setattr(lab, "connections", lambda state: db_roles)
    monkeypatch.setattr(
        sys, "argv", ["aegis.replay", "--tenant", "a", "--event-time-only", str(key)]
    )
    replay_module.main()
    assert json.loads(capsys.readouterr().out) == report

    monkeypatch.setattr(sys, "argv", ["aegis.replay", "--tenant", "a", str(key)])
    with pytest.raises(SystemExit) as exit_status:
        replay_module.main()
    captured = capsys.readouterr()
    assert (
        exit_status.value.code == 2
        and captured.out == ""
        and "--event-time-only" in captured.err
    )
    simulated = prepare(
        root,
        altered(lambda m: m.update(external_case_id="simulated-case")),
        tenant=UUID(int=1),
    )
    simulated_id = writer.ingest(simulated)["case_id"]
    with pytest.raises(ValueError, match="event_time_only_case_required"):
        replay_module.archival_replay(reader, simulated_id, root)
