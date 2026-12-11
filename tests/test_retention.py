"""Operator-only T18 drill on throwaway native databases."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
import pytest
from test_retrieval import seed_incident

from aegis.retention import maintain_passages
from aegis.retrieval import search
from aegis.store import FoundationStore

START = datetime(2026, 12, 1, tzinfo=UTC)
DAY = timedelta(days=1)


def seed_canary(db_roles, tmp_path):
    incident = seed_incident(db_roles, "a", tmp_path)
    reader = FoundationStore(db_roles["a_reader"])
    scope = reader.registration()
    key = uuid4()
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            """INSERT INTO aegis.passage
            VALUES (%s,%s,%s,%s,%s,1,'RETENTION_CANARY',0,%s,%s,%s,NULL)""",
            (*scope, key, uuid4(), START, START, START + 60 * DAY),
        )
    return reader, incident, scope, key


def test_expiry_removes_index_and_blocks_old_snapshot(db_roles, tmp_path):
    reader, incident, scope, key = seed_canary(db_roles, tmp_path)
    other = FoundationStore(db_roles["b_reader"]).registration()
    assert search(reader, incident, "RETENTION_CANARY")[0]["passage_id"] == key
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            """INSERT INTO aegis.passage
            VALUES (%s,%s,%s,%s,%s,1,'control',0,%s,%s,%s,NULL)""",
            (*other, key, uuid4(), START, START, START + 60 * DAY),
        )
        snapshot = maintain_passages(db, scope, START + 29 * DAY, backup=True)
        assert snapshot is not None
        db.execute("CREATE TEMP TABLE stale AS TABLE aegis.passage_backup")
        maintain_passages(db, scope, START + 30 * DAY)
        assert db.execute("SELECT tenant_id FROM aegis.passage").fetchall() == [
            (other[0],)
        ]
        assert not db.execute("SELECT FROM aegis.passage_backup").fetchall()
        # Reintroduce a stale copy with a later acquisition time to isolate the ledger check.
        db.execute("UPDATE stale SET acquired_at=%s", (START + DAY,))
        db.execute("INSERT INTO aegis.passage_backup TABLE stale")
        maintain_passages(db, scope, START + 30 * DAY, restore=snapshot)
        assert db.execute(
            "SELECT tenant_id, passage_id FROM aegis.passage_tombstone"
        ).fetchall() == [(scope[0], key)]
        assert not db.execute("SELECT FROM aegis.passage_backup").fetchall()
    assert reader.passages(incident) == []
    assert search(reader, incident, "RETENTION_CANARY") == []


def test_rotation_and_restore_at_boundary(db_roles, tmp_path):
    reader, incident, scope, key = seed_canary(db_roles, tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        snapshot = maintain_passages(db, scope, START, backup=True)
        assert snapshot is not None
        db.execute("DELETE FROM aegis.passage")
        maintain_passages(
            db, scope, START + 14 * DAY - timedelta(seconds=1), restore=snapshot
        )
    assert reader.passages(incident)[0]["passage_id"] == key
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("DELETE FROM aegis.passage")
        maintain_passages(db, scope, START + 14 * DAY, restore=snapshot)
        assert not db.execute("SELECT FROM aegis.passage_backup").fetchall()
    assert reader.passages(incident) == []


@pytest.mark.parametrize("role", ["a_reader", "a_ingestor", "a_evaluator"])
def test_runtime_cannot_manage_or_read_backups(db_roles, tmp_path, role):
    _, _, scope, _ = seed_canary(db_roles, tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        maintain_passages(db, scope, START, backup=True)
    with psycopg.connect(db_roles[role]) as db:
        with pytest.raises(PermissionError):
            maintain_passages(db, scope, START, backup=True)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
            db.execute("SELECT * FROM aegis.passage_backup")
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
            db.execute("SELECT * FROM aegis.passage_tombstone")


def test_restore_requires_existing_ledger(db_roles, tmp_path):
    reader, incident, scope, _ = seed_canary(db_roles, tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        snapshot = maintain_passages(db, scope, START, backup=True)
        assert snapshot is not None
        db.execute("DELETE FROM aegis.passage")
        db.execute("DROP TABLE aegis.passage_tombstone")
        with pytest.raises(ValueError, match="retention_state_missing"):
            maintain_passages(db, scope, START, restore=snapshot)
        with pytest.raises(ValueError, match="retention_state_missing"):
            maintain_passages(db, scope, START)
    assert reader.passages(incident) == []


def test_shorter_source_validity_overrides_retention(db_roles, tmp_path):
    reader, incident, scope, _ = seed_canary(db_roles, tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("UPDATE aegis.passage SET valid_until=%s", (START + DAY,))
        snapshot = maintain_passages(db, scope, START, backup=True)
        assert snapshot is not None
        maintain_passages(db, scope, START + DAY, restore=snapshot)
        assert not db.execute("SELECT FROM aegis.passage_backup").fetchall()
    assert reader.passages(incident) == []
