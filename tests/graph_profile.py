"""Explicit profile requiring the locked graph extra and native PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from test_retrieval import seed_incident

from aegis.investigation import Investigation
from aegis.store import ScopeDenied


def test_graph_restarts_and_reports_one_abstention(db_roles, tmp_path):
    from aegis.offline_graph import investigate

    key = seed_incident(db_roles, "a", tmp_path)
    starter = Investigation(db_roles["a_ingestor"])
    run = starter.start(key, 1)
    first = Investigation(db_roles["a_worker"])
    assert first.reserve(run) == 1
    incident = starter.get_incident(key)
    assert incident and incident["state"] == "investigating"
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.investigation SET lease_until=clock_timestamp() WHERE run_id=%s",
            (run,),
        )

    def delivery(_):
        return investigate(Investigation(db_roles["a_worker"]), run, tmp_path)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(delivery, range(2)))
    result = delivery(None)
    assert result["decision"] == "abstained" and result["observation"] == "supported"
    checkpoint = starter.status(run)
    assert checkpoint and checkpoint["reads"] == 2
    incident = starter.get_incident(key)
    assert incident and incident["state"] == "reported" and incident["revision"] == 3
    with psycopg.connect(db_roles["a_reader"]) as db:
        assert db.execute(
            "SELECT count(*) FROM aegis.audit_event WHERE name='incident.reported'"
        ).fetchone() == (1,)
    next(tmp_path.glob("*/*.parquet")).write_bytes(b"corrupt after publication")
    assert delivery(None)["observation"] == "abstained"
    with pytest.raises(ScopeDenied):
        investigate(Investigation(db_roles["b_worker"]), run, tmp_path)


def test_graph_missing_partition_returns_no_supported_claim(db_roles, tmp_path):
    from aegis.offline_graph import investigate

    key = seed_incident(db_roles, "a", tmp_path)
    run = Investigation(db_roles["a_ingestor"]).start(key, 1)
    next(tmp_path.glob("*/*.parquet")).write_bytes(b"broken")
    result = investigate(Investigation(db_roles["a_worker"]), run, tmp_path)
    assert result["decision"] == "abstained" and result["observation"] == "abstained"


def test_terminal_audit_rollback_deadline_and_reader_denial(db_roles, tmp_path):
    from aegis.offline_graph import investigate

    incident = seed_incident(db_roles, "a", tmp_path)
    run = Investigation(db_roles["a_ingestor"]).start(incident, 1)
    worker = Investigation(db_roles["a_worker"])
    assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    with pytest.raises(ScopeDenied):
        Investigation(db_roles["a_reader"]).close_report(run, "supported")
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "ALTER TABLE aegis.audit_event ADD CONSTRAINT fail_report CHECK(name<>'incident.reported')"
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        investigate(worker, run, tmp_path)
    assert worker.report(run) is None
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("ALTER TABLE aegis.audit_event DROP CONSTRAINT fail_report")
        db.execute(
            "UPDATE aegis.investigation SET deadline=clock_timestamp() WHERE run_id=%s",
            (run,),
        )
    assert investigate(worker, run, tmp_path)["observation"] == "abstained"


@pytest.mark.parametrize("profile", ["offline-trigger-v1", "offline-evidence-v2"])
def test_submission_to_terminal_http_view(db_roles, tmp_path, monkeypatch, profile):
    import json
    import secrets
    from uuid import UUID, uuid4

    from fastapi.testclient import TestClient

    from aegis.api import create_app
    from aegis.offline_graph import investigate

    worker = Investigation(db_roles["a_worker"])
    incident = seed_incident(db_roles, "a", tmp_path)
    token = secrets.token_urlsafe(32)
    import hashlib

    config = {
        "store_root": str(tmp_path),
        "artifacts": {},
        "principals": [
            {
                "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                "tenant_id": str(UUID(int=1)),
                "dsn": db_roles["a_ingestor"],
                "artifact_handles": [],
            }
        ],
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(config))
    registry.chmod(0o600)
    monkeypatch.setenv("AEGIS_API_CONFIG", str(registry))
    with TestClient(
        create_app(), base_url="http://127.0.0.1", client=("127.0.0.1", 41000)
    ) as client:
        auth = {"Authorization": "Bearer " + token}
        uri = f"/v1/incidents/{incident}/runs"
        headers = auth | {"Idempotency-Key": str(uuid4())}
        payload = {"profile": profile, "expected_revision": 1}
        response = client.post(uri, headers=headers, json=payload)
        assert response.status_code == 202
        receipt = response.json()
        assert (
            investigate(worker, UUID(receipt["run_id"]), tmp_path)["decision"]
            == "abstained"
        )
        view = client.get(receipt["status_url"], headers=auth).json()
        assert (
            view["report"]["decision"] == "abstained"
            and view["verification"]["decision"] == "supported"
        )
        assert view["permitted_actions"] == []
        detail = client.get(f"/v1/incidents/{incident}", headers=auth).json()
        assert detail["state"] == "reported" and detail["revision"] == 3
        assert client.post(uri, headers=headers, json=payload).json() == receipt


def test_registry_graph_replays_once_and_rejects_profile_change(db_roles, tmp_path):
    import json
    from uuid import UUID, uuid4

    from aegis.lab import ROOT
    from aegis.offline_graph import investigate
    from aegis.store import ImportConflict

    incident = seed_incident(db_roles, "a", tmp_path)
    starter = Investigation(db_roles["a_ingestor"])
    worker = Investigation(db_roles["a_worker"])
    corpus = json.loads((ROOT / "fixtures/runbooks/headings.json").read_bytes())
    ref = uuid4()
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            """INSERT INTO aegis.passage(tenant_id,resource_id,source_id,passage_id,document_id,
        revision,body,offset_start,acquired_at,valid_from,valid_until)
        VALUES(%s,%s,%s,%s,%s,2,%s,0,%s,%s,%s)""",
            (
                *worker.registration(),
                ref,
                ref,
                corpus["passages"][3],
                corpus["acquired_at"],
                corpus["valid_from"],
                corpus["valid_until"],
            ),
        )
    receipt = starter.submit(incident, 1, "offline-evidence-v2", "c" * 64)
    assert receipt and receipt["budget"] == {
        "deadline_seconds": 90,
        "model_requests": 0,
        "read_attempts": 5,
    }
    run = UUID(receipt["run_id"])
    with pytest.raises(ImportConflict):
        starter.submit(incident, 1, "offline-trigger-v1", "a" * 64)
    for _ in range(2):
        result = investigate(worker, run, tmp_path)
        assert (result["decision"], result["observation"], result["graph_version"]) == (
            "abstained",
            "supported",
            "offline-evidence-graph.v2",
        )
    with psycopg.connect(db_roles["admin"]) as db:
        rows = db.execute(
            "SELECT tool,outcome,receipt_sha256,evidence_ref FROM aegis.registry_read ORDER BY tool"
        ).fetchall()
    assert [r[0] for r in rows] == ["find_passages", "read_evidence", "read_window"]
    assert all(r[1] == "ok" and len(r[2]) == 64 for r in rows)
    assert rows[0][3] == ref
    status = worker.status(run)
    assert status and status["reads"] == 4
    assert starter.submit(incident, 1, "offline-evidence-v2", "c" * 64) == receipt


def test_registry_read_crash_is_fenced_and_abstains(db_roles, tmp_path):
    from uuid import UUID

    from aegis.offline_graph import investigate
    from aegis.store import ImportConflict

    incident = seed_incident(db_roles, "a", tmp_path)
    starter = Investigation(db_roles["a_ingestor"])
    receipt = starter.submit(incident, 1, "offline-evidence-v2", "e" * 64)
    assert receipt is not None
    run = UUID(receipt["run_id"])
    worker = Investigation(db_roles["a_worker"])
    assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    with pytest.raises(ScopeDenied):
        Investigation(db_roles["a_reader"]).registry_step(run, "read_window")
    with pytest.raises(ScopeDenied):
        Investigation(db_roles["b_worker"]).registry_step(run, "read_window")
    with pytest.raises(ImportConflict):
        worker.registry_step(run, "read_evidence")
    reserved = worker.registry_step(run, "read_window")
    assert reserved["state"] == "reserved"
    assert investigate(worker, run, tmp_path)["state"] == "observed"
    assert worker.report(run) is None
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.registry_read SET lease_until=clock_timestamp() WHERE run_id=%s",
            (run,),
        )
    assert (
        worker.registry_step(
            run, "read_window", fence=UUID(reserved["fence"]), digest="0" * 64
        )["state"]
        == "unavailable"
    )
    result = investigate(worker, run, tmp_path)
    status = worker.status(run)
    assert result["decision"] == "abstained" and status and status["reads"] == 2


def test_registry_whole_run_timeout_closes_pending_audit(db_roles, tmp_path):
    from uuid import UUID

    from aegis.offline_graph import investigate

    incident = seed_incident(db_roles, "a", tmp_path)
    receipt = Investigation(db_roles["a_ingestor"]).submit(
        incident, 1, "offline-evidence-v2", "e" * 64
    )
    assert receipt
    run = UUID(receipt["run_id"])
    worker = Investigation(db_roles["a_worker"])
    assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    assert worker.registry_step(run, "read_window")["state"] == "reserved"
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.investigation SET deadline=clock_timestamp() WHERE run_id=%s",
            (run,),
        )
    assert investigate(worker, run, tmp_path)["observation"] == "abstained"
    with psycopg.connect(db_roles["admin"]) as db:
        assert db.execute(
            "SELECT outcome FROM aegis.registry_read WHERE run_id=%s", (run,)
        ).fetchone() == ("unavailable",)
        assert db.execute(
            "SELECT count(*) FROM aegis.audit_event WHERE name='tool.unavailable'"
        ).fetchone() == (1,)


@pytest.mark.parametrize("db_roles", ["template0"], indirect=True)
def test_upgrade_preserves_existing_v1_receipt_and_report(db_roles, tmp_path):
    import json
    from typing import LiteralString, cast
    from uuid import UUID

    from aegis.lab import FIXTURE, ROOT, migrate_registry, migrate_submission

    manifest = json.loads((FIXTURE / "manifest.json").read_bytes())
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            cast(LiteralString, (ROOT / "migrations/001_foundation.sql").read_text())
        )
        migrate_submission(db)
        assert db.execute("SELECT to_regclass('aegis.registry_read')").fetchone() == (
            None,
        )
        for login in ("a_ingestor", "a_worker"):
            db.execute(
                "INSERT INTO aegis.principal_scope VALUES (%s,%s,%s,%s)",
                (login, UUID(int=1), manifest["resource_id"], manifest["source_id"]),
            )
    incident = seed_incident(db_roles, "a", tmp_path)
    starter = Investigation(db_roles["a_ingestor"])
    worker = Investigation(db_roles["a_worker"])
    receipt = starter.submit(incident, 1, "offline-trigger-v1", "e" * 64)
    assert receipt and receipt["budget"]["read_attempts"] == 2
    run = UUID(receipt["run_id"])
    assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    worker.close_report(run, "abstained")
    original = worker.report(run)
    assert original and original["graph_version"] == "offline-trigger-graph.v1"
    with psycopg.connect(db_roles["admin"]) as db:
        migrate_registry(db)
        migrate_registry(db)
    assert starter.submit(incident, 1, "offline-trigger-v1", "e" * 64) == receipt
    assert worker.report(run) == original


def test_blocked_local_read_obeys_execution_timeout(db_roles, tmp_path):
    import time

    incident = seed_incident(db_roles, "a", tmp_path)
    worker = Investigation(db_roles["a_worker"])
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("LOCK TABLE aegis.passage IN ACCESS EXCLUSIVE MODE")
        with ThreadPoolExecutor(1) as pool:
            deadline = time.monotonic() + 4
            read = pool.submit(
                worker.read_with_timeout,
                incident,
                {"tool": "find_passages", "query": "latency", "limit": 1},
                tmp_path,
                4,
            )
            while time.monotonic() < deadline:
                db.execute("SELECT pg_stat_clear_snapshot()")
                waiting = db.execute("""SELECT EXISTS(SELECT FROM pg_stat_activity
                    WHERE datname=current_database() AND usename='a_worker' AND wait_event_type='Lock'
                    AND query LIKE '%aegis.visible_passages%')""").fetchone()
                if waiting == (True,):
                    break
                time.sleep(0.05)
            else:
                pytest.fail("resolver did not reach the locked passage query")
            with pytest.raises(TimeoutError, match="tool_timeout"):
                read.result(timeout=5)
