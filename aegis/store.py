"""Native PostgreSQL boundary for immutable P1 case publication and scoped reads."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import psycopg
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb

if TYPE_CHECKING:
    from aegis.ingestion import PreparedCase


class ScopeDenied(PermissionError):
    """No active grant for the requested P1 operation."""


class CapacityExceeded(ValueError):
    """Tenant admission or principal request budget is exhausted."""


class ImportConflict(ValueError):
    """The registered revision already identifies different data."""


class FoundationStore:
    def __init__(self, dsn: str):
        self._dsn = dsn

    @contextmanager
    def _connection(self) -> Iterator[psycopg.Connection[DictRow]]:
        try:
            with psycopg.Connection[DictRow].connect(
                self._dsn, row_factory=dict_row
            ) as db:
                db.execute("SET LOCAL TIME ZONE 'UTC'")
                yield db
        except psycopg.errors.InsufficientPrivilege:
            raise ScopeDenied("scope_denied") from None
        except psycopg.Error as exc:
            if exc.sqlstate == "AE002":
                raise CapacityExceeded("run_capacity") from None
            if exc.sqlstate == "AE001":
                raise ImportConflict("revision_conflict") from None
            raise

    @staticmethod
    def _identity(
        db: psycopg.Connection[DictRow], *, evaluator: bool = False
    ) -> DictRow:
        identity = db.execute("SELECT * FROM aegis.identity_scope()").fetchone()
        allowed = ("evaluator",) if evaluator else ("reader", "ingestor")
        if identity is None or identity["authority"] not in allowed:
            raise ScopeDenied("scope_denied")
        return identity

    def registration(self) -> tuple[UUID, UUID, UUID]:
        with self._connection() as db:
            scope = self._identity(db)
            return scope["tenant_id"], scope["resource_id"], scope["source_id"]

    def scope(self) -> tuple[UUID, UUID]:
        tenant, resource, _ = self.registration()
        return tenant, resource

    def tenant_id(self) -> UUID:
        return self.scope()[0]

    def can_ingest(self) -> bool:
        with self._connection() as db:
            return self._identity(db)["authority"] == "ingestor"

    def quarantine(self, manifest_digest: str, reason: str) -> None:
        with self._connection() as db:
            scope = self._identity(db)
            db.execute(
                """INSERT INTO aegis.quarantine
                   (tenant_id,resource_id,source_id,manifest_sha256,reason)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (
                    scope["tenant_id"],
                    scope["resource_id"],
                    scope["source_id"],
                    manifest_digest,
                    reason,
                ),
            )

    def ingest(self, prepared: PreparedCase) -> DictRow:
        with self._connection() as db:
            row = db.execute(
                """SELECT * FROM aegis.publish_case(
                   %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    prepared.tenant_id,
                    prepared.resource_id,
                    prepared.source_id,
                    prepared.external_case_id,
                    prepared.revision,
                    prepared.manifest_sha256,
                    prepared.source_sha256,
                    prepared.observation_sha256,
                    prepared.partition_sha256,
                    prepared.partition_path,
                    Jsonb(prepared.manifest),
                    Jsonb(prepared.snapshot),
                ),
            ).fetchone()
            if row is None:
                raise RuntimeError("missing_publication_receipt")
            return row

    def get_case(self, case_id: UUID) -> DictRow | None:
        with self._connection() as db:
            self._identity(db)
            return db.execute(
                """SELECT m.case_id,j.job_id,j.state,m.resource_id,m.source_id,m.external_case_id,
                          m.revision,m.manifest_sha256,m.source_sha256,m.observation_sha256,
                          m.partition_sha256,m.snapshot FROM aegis.case_manifest m
                   JOIN aegis.job j USING (tenant_id,case_id) WHERE m.case_id=%s""",
                (case_id,),
            ).fetchone()

    def get_job(self, job_id: UUID) -> DictRow | None:
        with self._connection() as db:
            self._identity(db)
            return db.execute(
                "SELECT job_id,case_id,state FROM aegis.job WHERE job_id=%s", (job_id,)
            ).fetchone()

    def seal_label(self, case_id: UUID, label: dict[str, Any]) -> None:
        with self._connection() as db:
            self._identity(db, evaluator=True)
            db.execute("SELECT aegis.seal_label(%s,%s)", (case_id, Jsonb(label)))

    def get_label(self, case_id: UUID) -> dict[str, Any] | None:
        with self._connection() as db:
            self._identity(db, evaluator=True)
            row = db.execute(
                "SELECT label FROM aegis.sealed_label WHERE case_id=%s", (case_id,)
            ).fetchone()
            return row["label"] if row is not None else None

    def open_incident(
        self,
        case_id: UUID,
        cutoff: datetime,
        service: str,
        latency_ms: float,
        sample_count: int,
    ) -> UUID:
        with self._connection() as db:
            row = db.execute(
                "SELECT aegis.open_incident(%s,%s,%s,%s,%s) AS id",
                (case_id, cutoff, service, latency_ms, sample_count),
            ).fetchone()
            if row is None:
                raise RuntimeError("missing_incident_receipt")
            return row["id"]

    def get_incident(self, incident_id: UUID) -> DictRow | None:
        with self._connection() as db:
            self._identity(db)
            return db.execute(
                """SELECT i.incident_id,i.case_id,i.revision AS detection_revision,
                          i.revision + CASE WHEN p.run_id IS NOT NULL THEN 2
                              WHEN r.reads>0 OR r.state='expired' THEN 1 ELSE 0 END AS revision,
                          CASE WHEN p.run_id IS NOT NULL THEN 'reported'
                               WHEN r.state IN ('expired','budget_exhausted') THEN 'manual'
                               WHEN r.reads>0 THEN 'investigating' ELSE i.state END AS state,
                          i.detector,i.created_at,i.cutoff,i.service,i.latency_ms,i.sample_count
                   FROM aegis.incident i LEFT JOIN aegis.investigation r
                     ON r.tenant_id=i.tenant_id AND r.incident_id=i.incident_id AND r.incident_revision=i.revision
                   LEFT JOIN aegis.offline_report p ON p.tenant_id=r.tenant_id AND p.run_id=r.run_id
                   WHERE i.incident_id=%s""",
                (incident_id,),
            ).fetchone()

    def passages(
        self, incident_id: UUID, passage_id: UUID | None = None
    ) -> list[DictRow]:
        with self._connection() as db:
            self._identity(db)
            rows = db.execute(
                "SELECT * FROM aegis.visible_passages(%s,%s)", (incident_id, passage_id)
            ).fetchall()
            if len(rows) > 500:
                raise ValueError("corpus_capacity")
            return rows

    def nearest_passages(self, incident_id: UUID, query_vector: str) -> list[UUID]:
        with self._connection() as db:
            self._identity(db)
            return [
                row["passage_id"]
                for row in db.execute(
                    "SELECT passage_id FROM aegis.nearest_passages(%s,%s) ORDER BY distance,passage_id",
                    (incident_id, query_vector),
                )
            ]
