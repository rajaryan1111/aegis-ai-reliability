"""Socket-only PostgreSQL control journal and one-use queue for an enrolled trial."""

import json
import os
import secrets
import tempfile
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from aegis.investigation import local_socket_dsn
from research.experiments.p4.live_admission import SCOPE, create_file, private_read
from research.experiments.p4.target_store import canonical

CONFIG = "policy-connection.json"


def names(scope):
    suffix = UUID(scope["target"]).hex
    return "p4_live_" + suffix, "p4_policy_" + suffix


def provision(directory, scope, admin_dsn):
    """Operator-only. Publish a non-owner policy login only for a pristine trial."""
    if (directory / "audit.jsonl").exists() or (directory / CONFIG).exists():
        raise ValueError("new trial required for native control provisioning")
    schema, role = names(scope)
    schema_id, role_id = sql.Identifier(schema), sql.Identifier(role)
    audit, outbox = (sql.Identifier(schema, table) for table in ("audit", "outbox"))
    password = secrets.token_urlsafe(32)
    # Credentials never enter the runner, observer, browser or model.
    fields = conninfo_to_dict(local_socket_dsn(admin_dsn))
    policy = make_conninfo(
        host=fields["host"],
        port=fields["port"],
        dbname=fields["dbname"],
        user=role,
        password=password,
        connect_timeout=5,
    )
    config = canonical({"scope": {k: scope[k] for k in SCOPE}, "dsn": policy})
    with psycopg.connect(admin_dsn) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(schema_id))
        db.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                role_id, sql.Literal(password)
            )
        )
        db.execute(
            sql.SQL(
                "CREATE TABLE {} (seq bigint PRIMARY KEY CHECK (seq > 0), line bytea NOT NULL)"
            ).format(audit)
        )
        # The approval and intent references are inserted in the same transaction as the queue.
        db.execute(
            sql.SQL("""CREATE TABLE {} (
            proposal uuid PRIMARY KEY, nonce uuid UNIQUE NOT NULL,
            approved_seq bigint UNIQUE NOT NULL REFERENCES {} (seq),
            intent_seq bigint UNIQUE NOT NULL REFERENCES {} (seq),
            grant_bytes bytea NOT NULL, signature bytea NOT NULL,
            CHECK (intent_seq = approved_seq + 1))""").format(outbox, audit, audit)
        )
        db.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC").format(schema_id))
        db.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema_id, role_id))
        db.execute(
            sql.SQL("GRANT SELECT, INSERT ON {}, {} TO {}").format(
                audit, outbox, role_id
            )
        )
        # Publish the restricted credential before commit. A failed commit/connection
        # keeps the trial closed; never silently reinitialize existing state.
        create_file(directory / CONFIG, config)


class Control:
    def __init__(self, directory: Path, scope):
        cfg = json.loads(private_read(directory / CONFIG))
        schema, role = names(scope)
        self.dsn = local_socket_dsn(cfg["dsn"])
        if cfg["scope"] != scope or conninfo_to_dict(self.dsn)["user"] != role:
            raise PermissionError("policy registration scope mismatch")
        self.audit = sql.Identifier(schema, "audit")
        self.outbox = sql.Identifier(schema, "outbox")

    def rows(self):
        with psycopg.connect(self.dsn) as db:
            records = db.execute(
                sql.SQL("SELECT line FROM {} ORDER BY seq").format(self.audit)
            )
            return [bytes(row[0]) for row in records]

    def append(self, rows, packet=None):
        with psycopg.connect(self.dsn) as db:
            db.execute("SET LOCAL synchronous_commit TO on")
            for row in rows:
                db.execute(
                    sql.SQL("INSERT INTO {} (seq,line) VALUES (%s,%s)").format(
                        self.audit
                    ),
                    (row["seq"], canonical(row) + b"\n"),
                )
            if packet is not None:
                raw, signature = packet
                grant = json.loads(raw)
                db.execute(
                    sql.SQL("INSERT INTO {} VALUES (%s,%s,%s,%s,%s,%s)").format(
                        self.outbox
                    ),
                    (
                        grant["proposal"],
                        grant["nonce"],
                        rows[0]["seq"],
                        rows[1]["seq"],
                        raw,
                        signature,
                    ),
                )

    def packet(self, proposal):
        with psycopg.connect(self.dsn) as db:
            row = db.execute(
                sql.SQL(
                    "SELECT grant_bytes,signature FROM {} WHERE proposal=%s"
                ).format(self.outbox),
                (proposal,),
            ).fetchone()
        if row is None:
            raise PermissionError("durable dispatch unavailable")
        return bytes(row[0]), bytes(row[1])


def project(path, raw):
    """Publish the full, committed journal atomically, including after a lost commit ACK."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        name = Path(f.name)
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
            os.replace(name, path)
            dfd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        finally:
            name.unlink(missing_ok=True)
