"""T18 operator drill for synthetic passages in disposable, socket-only lab databases."""

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import psycopg


def maintain_passages(
    db: psycopg.Connection,
    scope: tuple[UUID, UUID, UUID],
    now: datetime,
    *,
    backup: bool = False,
    restore: UUID | None = None,
) -> UUID | None:
    """Expire scoped copies first. A local logical snapshot never includes vectors."""
    if (
        db.info.user != "admin"
        or not db.info.host.startswith("/")
        or not re.fullmatch("case_[0-9a-f]{32}", db.info.dbname)
    ):
        raise PermissionError("disposable_lab_only")
    if now.utcoffset() is None or (backup and restore is not None):
        raise ValueError("invalid_retention_request")
    now = now.astimezone(UTC)
    cutoff = now - timedelta(days=30)
    with db.transaction():
        db.execute("LOCK TABLE aegis.passage IN SHARE ROW EXCLUSIVE MODE")
        # Only bootstrap an empty database. An orphaned snapshot must fail closed.
        tables = db.execute(
            """SELECT to_regclass('aegis.passage_tombstone'),
                      to_regclass('aegis.passage_backup')"""
        ).fetchone()
        if tables == (None, None) and restore is None:
            db.execute(
                """CREATE TABLE aegis.passage_tombstone (
                tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
                passage_id uuid NOT NULL, expired_at timestamptz NOT NULL,
                PRIMARY KEY (tenant_id,resource_id,source_id,passage_id));
                CREATE TABLE aegis.passage_backup (
                LIKE aegis.passage, snapshot_id uuid NOT NULL, copied_at timestamptz NOT NULL,
                PRIMARY KEY (snapshot_id,tenant_id,passage_id))"""
            )
        elif tables is None or None in tables:
            raise ValueError("retention_state_missing")
        db.execute(
            """INSERT INTO aegis.passage_tombstone
            SELECT tenant_id,resource_id,source_id,passage_id,%s FROM aegis.passage
            WHERE (tenant_id,resource_id,source_id)=(%s,%s,%s)
              AND (acquired_at<=%s OR valid_until<=%s OR revoked_at IS NOT NULL)
            ON CONFLICT DO NOTHING""",
            (now, *scope, cutoff, now),
        )
        if db.execute("SELECT to_regclass('aegis.passage_vector')").fetchone() != (
            None,
        ):
            db.execute(
                """DELETE FROM aegis.passage_vector v USING aegis.passage p
                JOIN aegis.passage_tombstone t USING (tenant_id,resource_id,source_id,passage_id)
                WHERE (p.tenant_id,p.resource_id,p.source_id)=(%s,%s,%s)
                  AND (v.tenant_id,v.passage_id)=(p.tenant_id,p.passage_id)""",
                scope,
            )
        db.execute(
            """DELETE FROM aegis.passage p USING aegis.passage_tombstone t
            WHERE (p.tenant_id,p.resource_id,p.source_id)=(%s,%s,%s)
              AND (p.tenant_id,p.resource_id,p.source_id,p.passage_id)
                = (t.tenant_id,t.resource_id,t.source_id,t.passage_id)""",
            scope,
        )
        db.execute(
            """DELETE FROM aegis.passage_backup b
            WHERE (tenant_id,resource_id,source_id)=(%s,%s,%s)
              AND (copied_at<=%s OR acquired_at<=%s OR valid_until<=%s OR revoked_at IS NOT NULL
                OR EXISTS (SELECT FROM aegis.passage_tombstone t WHERE
                (b.tenant_id,b.resource_id,b.source_id,b.passage_id)
                = (t.tenant_id,t.resource_id,t.source_id,t.passage_id)))""",
            (*scope, now - timedelta(days=14), cutoff, now),
        )
        if restore is not None:
            db.execute(
                """INSERT INTO aegis.passage
                SELECT tenant_id,resource_id,source_id,passage_id,document_id,revision,
                    body,offset_start,acquired_at,valid_from,valid_until,revoked_at
                FROM aegis.passage_backup WHERE (tenant_id,resource_id,source_id)=(%s,%s,%s)
                    AND snapshot_id=%s AND copied_at<=%s
                ON CONFLICT (tenant_id,passage_id) DO NOTHING""",
                (*scope, restore, now),
            )
        if backup:
            snapshot = uuid4()
            db.execute(
                """INSERT INTO aegis.passage_backup SELECT p.*,%s,%s FROM aegis.passage p
                WHERE (tenant_id,resource_id,source_id)=(%s,%s,%s)""",
                (snapshot, now, *scope),
            )
            return snapshot
    return None
