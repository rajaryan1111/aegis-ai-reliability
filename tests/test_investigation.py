"""Restricted native sessions exercise the offline incident investigation checkpoint."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest
from test_retrieval import seed_incident

from aegis.store import ScopeDenied


def test_restart_duplicate_delivery_and_authority(db_roles, tmp_path):
    from aegis.investigation import Investigation

    incident = seed_incident(db_roles, "a", tmp_path)
    writer = Investigation(db_roles["a_ingestor"])
    worker = Investigation(db_roles["a_worker"])
    reader = Investigation(db_roles["a_reader"])
    other = Investigation(db_roles["b_worker"])
    with ThreadPoolExecutor(4) as pool:
        keys = list(pool.map(lambda _: writer.start(incident, 1), range(4)))
    assert len(set(keys)) == 1
    key = keys[0]
    assert other.status(key) is None
    for actor in (reader, writer, other):
        with pytest.raises(ScopeDenied):
            actor.reserve(key)
    with pytest.raises(ScopeDenied):
        worker.start(incident, 1)
    # The child commits its reservation, then exits before the scoped read.
    code = """import json,sys
from uuid import UUID
from aegis.investigation import Investigation
dsn,key=json.load(sys.stdin)
print(Investigation(dsn).reserve(UUID(key)))"""
    child = subprocess.run(
        [sys.executable, "-c", code],
        input=json.dumps([db_roles["a_worker"], str(key)]),
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    first = int(child.stdout)
    assert first == 1 and worker.reserve(key) is None
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.investigation SET lease_until=clock_timestamp() WHERE run_id=%s",
            (key,),
        )
    with ThreadPoolExecutor(4) as pool:
        granted = list(pool.map(lambda _: worker.reserve(key), range(4)))
    assert granted.count(2) == 1 and granted.count(None) == 3
    assert not Investigation(db_roles["a_worker"]).complete_read(key, 2)
    assert not worker.complete_read(key, first)
    assert worker.complete_read(key, 2) and not worker.complete_read(key, 2)
    status = reader.status(key)
    assert status and status["state"] == "observed" and status["reads"] == 2
    assert (
        status["evidence"]["service"] == "svc-02"
        and status["evidence"]["sample_count"] == 4
    )
    assert worker.reserve(key) is None
    with psycopg.connect(db_roles["a_reader"]) as db:
        names = [
            r[0]
            for r in db.execute("SELECT name FROM aegis.audit_event ORDER BY sequence")
        ]
        assert names[-4:] == [
            "run.opened",
            "read.reserved",
            "read.reserved",
            "read.observed",
        ]


def test_deadline_retry_exhaustion_and_revocation(db_roles, tmp_path):
    from aegis.investigation import Investigation

    incident = seed_incident(db_roles, "a", tmp_path)
    writer = Investigation(db_roles["a_ingestor"])
    worker = Investigation(db_roles["a_worker"])
    with pytest.raises(ValueError):
        writer.start(incident, 99)
    key = writer.start(incident, 1)
    with pytest.raises(ScopeDenied):
        worker.complete_read(uuid4(), 1)
    for fence in [1, 2]:
        assert worker.reserve(key) == fence
        with psycopg.connect(db_roles["admin"]) as db:
            db.execute(
                "UPDATE aegis.investigation SET lease_until=clock_timestamp() WHERE run_id=%s",
                (key,),
            )
    assert worker.reserve(key) is None and not worker.complete_read(key, 2)
    status = writer.status(key)
    assert status and status["state"] == "budget_exhausted"
    incident_b = seed_incident(db_roles, "b", tmp_path)
    key_b = Investigation(db_roles["b_ingestor"]).start(incident_b, 1)
    other = Investigation(db_roles["b_worker"])
    assert other.reserve(key_b) == 1
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.investigation SET deadline=clock_timestamp() WHERE run_id=%s",
            (key_b,),
        )
    assert not other.complete_read(key_b, 1)
    status = other.status(key_b)
    assert status and status["state"] == "expired"
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("DELETE FROM aegis.principal_scope WHERE login_name='b_worker'")
    with pytest.raises(ScopeDenied):
        other.reserve(key_b)


def test_tenant_admission_counts_invisible_resource_and_audit_rollback(
    db_roles, tmp_path
):
    from aegis.investigation import Investigation

    incident = seed_incident(db_roles, "a", tmp_path)
    writer = Investigation(db_roles["a_ingestor"])
    # Register a distinct source revision under a new scope for the second login.
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("""UPDATE aegis.principal_scope SET tenant_id=(SELECT tenant_id FROM aegis.principal_scope
                   WHERE login_name='a_ingestor') WHERE login_name='b_ingestor'""")
    from aegis.ingestion import ingest_registered
    from aegis.lab import FIXTURE

    actor = Investigation(db_roles["b_ingestor"])
    manifest = json.loads((FIXTURE / "manifest.json").read_bytes())
    resource = uuid4()
    source = uuid4()
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.principal_scope SET resource_id=%s,source_id=%s WHERE login_name='b_ingestor'",
            (resource, source),
        )
    from aegis.replay import replay

    keys = []
    for i in (1, 2):
        manifest.update(resource_id=str(resource), source_id=str(source), revision=i)
        prepared = ingest_registered(
            json.dumps(manifest).encode(),
            (FIXTURE / "telemetry.json").read_bytes(),
            tenant_id=actor.tenant_id(),
            store_root=tmp_path,
        )
        other = replay(actor, actor.ingest(prepared)["case_id"], tmp_path)
        assert other is not None
        keys.append(other)
    run_a = writer.start(incident, 1)
    assert actor.status(run_a) is None
    actor.start(keys[0], 1)
    with pytest.raises(ValueError, match="capacity"):
        actor.start(keys[1], 1)
    worker = Investigation(db_roles["a_worker"])
    assert worker.reserve(run_a) == 1
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("ALTER TABLE aegis.audit_event ADD CHECK(name<>'read.observed')")
    with pytest.raises(psycopg.errors.CheckViolation):
        worker.complete_read(run_a, 1)
    status = writer.status(run_a)
    assert status and status["state"] == "reading"
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "ALTER TABLE aegis.audit_event DROP CONSTRAINT audit_event_name_check"
        )
    assert worker.complete_read(run_a, 1)
    with pytest.raises(ValueError, match="capacity"):
        actor.start(keys[1], 1)
    worker.close_report(run_a, "abstained")
    assert actor.start(keys[1], 1)


def test_t07_restricted_cli_end_to_end(db_roles, tmp_path):
    incident = seed_incident(db_roles, "a", tmp_path)

    def invoke(role, *args):
        result = subprocess.run(
            [sys.executable, "-m", "aegis.investigation", *args],
            env=os.environ | {"AEGIS_RUN_DSN": db_roles[role]},
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip()

    key = invoke("a_ingestor", "start", str(incident), "--revision", "1")
    observed = json.loads(invoke("a_worker", "read", key))
    assert observed["state"] == "observed" and observed["reads"] == 1
    assert json.loads(invoke("a_worker", "read", key)) == observed
    assert json.loads(invoke("a_reader", "status", key)) == observed
    assert json.loads(invoke("b_reader", "status", key)) is None
