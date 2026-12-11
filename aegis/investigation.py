"""Commit a bounded local trigger-read reservation before consuming it."""

import json
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

from aegis.store import FoundationStore, ScopeDenied


class Investigation(FoundationStore):
    def __init__(self, dsn: str):
        super().__init__(dsn)
        self._owner = uuid4()

    def start(self, incident_id: UUID, expected_revision: int) -> UUID:
        with self._connection() as db:
            row = db.execute(
                "SELECT aegis.begin_investigation(%s,%s) AS id",
                (incident_id, expected_revision),
            ).fetchone()
            if row is None:
                raise RuntimeError("missing_run_receipt")
            return row["id"]

    def submit(
        self, incident_id: UUID, expected_revision: int, profile: str, key_digest: str
    ) -> dict | None:
        with self._connection() as db:
            row = db.execute(
                "SELECT aegis.submit_run(%s,%s,%s,%s) AS receipt",
                (incident_id, expected_revision, profile, key_digest),
            ).fetchone()
            return row["receipt"] if row else None

    def _step(self, run_id: UUID, fence: int | None) -> int | None:
        with self._connection() as db:
            db.execute("SET LOCAL statement_timeout='10s'")
            row = db.execute(
                "SELECT aegis.step_trigger_read(%s,%s,%s) AS fence",
                (run_id, self._owner, fence),
            ).fetchone()
            return row["fence"] if row else None

    def reserve(self, run_id: UUID) -> int | None:
        return self._step(run_id, None)

    def complete_read(self, run_id: UUID, fence: int) -> bool:
        if type(fence) is not int or fence < 1:
            raise ValueError("invalid_fence")
        return self._step(run_id, fence) is not None

    def read_with_timeout(
        self, incident: UUID, request: dict, root: Path, seconds: float
    ) -> tuple[str, UUID | None]:
        if seconds <= 0:
            raise TimeoutError("tool_timeout")
        # Fixed local child; its credential and partition root travel only on stdin.
        job = {
            "dsn": self._dsn,
            "incident": str(incident),
            "request": request,
            "root": str(root),
        }
        try:
            child = subprocess.run(
                [sys.executable, "-m", "aegis.read_tools"],
                input=json.dumps(job).encode(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise TimeoutError("tool_timeout") from None
        if child.returncode == 3:
            raise ScopeDenied("scope_denied")
        if child.returncode:
            raise ValueError("tool_unavailable")
        digest, ref = json.loads(child.stdout)
        return digest, UUID(ref) if ref else None

    def registry_step(
        self,
        run_id: UUID,
        tool: str,
        *,
        fence: UUID | None = None,
        digest: str | None = None,
        evidence_ref: UUID | None = None,
    ) -> dict:
        with self._connection() as db:
            db.execute("SET LOCAL statement_timeout='10s'")
            row = db.execute(
                "SELECT aegis.registry_step(%s,%s,%s,%s,%s) AS result",
                (run_id, tool, fence, digest, evidence_ref),
            ).fetchone()
            if row is None:
                raise RuntimeError("missing_registry_receipt")
            return row["result"]

    def status(self, run_id: UUID):
        with self._connection() as db:
            self._identity(db)
            return db.execute(
                """SELECT run_id,incident_id,incident_revision,profile,state,
                    reads+(SELECT count(tool) FROM aegis.registry_read t
                           WHERE (t.tenant_id,t.run_id)=(r.tenant_id,r.run_id)) AS reads,
                    deadline,evidence
                    FROM aegis.investigation r WHERE run_id=%s""",
                (run_id,),
            ).fetchone()

    def verification_checkpoint(self, run_id: UUID, *, passage_id: UUID | None = None):
        with self._connection() as db:
            self._identity(db)
            return db.execute(
                """SELECT r.incident_id,r.incident_revision,r.evidence,
                          ARRAY[s.tenant_id,s.resource_id,s.source_id] AS scope,
                          CASE WHEN %(passage)s::uuid IS NOT NULL THEN
                              (SELECT to_jsonb(v) FROM aegis.visible_passages(r.incident_id,%(passage)s) v)
                          END AS passage,
                          CASE WHEN p.observation='abstained' THEN 'terminal_observation_abstained'
                               WHEN p.run_id IS NULL AND r.deadline<=clock_timestamp()
                                   THEN 'verification_deadline_expired' END AS abstention
                   FROM aegis.investigation r
                   LEFT JOIN aegis.offline_report p USING (tenant_id,run_id)
                   CROSS JOIN aegis.identity_scope() s
                   WHERE r.run_id=%(run)s AND r.state='observed'""",
                {"run": run_id, "passage": passage_id},
            ).fetchone()

    def close_report(self, run_id: UUID, observation: str) -> None:
        with self._connection() as db:
            db.execute(
                "SELECT aegis.close_offline_report(%s,%s)", (run_id, observation)
            )

    def report(self, run_id: UUID):
        with self._connection() as db:
            self._identity(db)
            return db.execute(
                """SELECT run_id,decision,observation,created_at,graph_version
                FROM aegis.offline_report WHERE run_id=%s""",
                (run_id,),
            ).fetchone()


def local_socket_dsn(dsn: str) -> str:
    from psycopg.conninfo import conninfo_to_dict

    fields = conninfo_to_dict(dsn)
    host = fields.get("host")
    if (
        not isinstance(host, str)
        or not host.startswith("/")
        or any(k in fields for k in ("service", "hostaddr"))
        or "," in host
    ):
        raise ValueError("local_socket_required")
    return dsn


def main() -> None:
    """Operator CLI. Inject only the restricted DSN for the requested step."""
    import argparse
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("incident", type=UUID)
    start.add_argument("--revision", required=True, type=int)
    for command in ("read", "status"):
        commands.add_parser(command).add_argument("run", type=UUID)
    graph = commands.add_parser("graph")
    graph.add_argument("run", type=UUID)
    graph.add_argument("--partitions", required=True, type=Path)
    args = parser.parse_args()
    dsn = local_socket_dsn(os.environ["AEGIS_RUN_DSN"])
    actor = Investigation(dsn)
    if args.command == "start":
        print(actor.start(args.incident, args.revision))
    elif args.command == "graph":
        from aegis.offline_graph import investigate

        print(json.dumps(investigate(actor, args.run, args.partitions), default=str))
    else:
        if args.command == "read":
            fence = actor.reserve(args.run)
            if fence is not None:
                actor.complete_read(args.run, fence)
        print(json.dumps(actor.status(args.run), default=str))


if __name__ == "__main__":
    main()
