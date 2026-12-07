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


def test_submission_to_terminal_http_view(db_roles, tmp_path, monkeypatch):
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
        payload = {"profile": "offline-trigger-v1", "expected_revision": 1}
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
