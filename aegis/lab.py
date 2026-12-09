"""Operator-only bootstrap for a local, socket-only PostgreSQL lab."""

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
from pathlib import Path
from typing import LiteralString, cast
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".aegis"
FIXTURE = ROOT / "fixtures" / "owned"


def private_file(path: Path, contents: str) -> None:
    with open(path, "x", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
        f.write(contents)


def initialize(root: Path) -> None:
    """Generate local credentials once. Never take over an existing directory."""
    if shutil.disk_usage(root.parent).free < 10 * 1024**3 + 256 * 1024**2:
        raise RuntimeError("Insufficient disk space for the lab and reserve")
    if len(os.fsencode(root)) > 85:
        raise ValueError("Choose a shorter checkout path for Unix sockets")
    root.mkdir(mode=0o700)
    password = secrets.token_urlsafe(32)
    password_path = root / "init-password"
    private_file(password_path, password)
    try:
        subprocess.run(
            [
                "initdb",
                "-D",
                str(root / "db"),
                "-U",
                "admin",
                "--auth-local=scram-sha-256",
                "--auth-host=reject",
                "--no-locale",
                "--encoding=UTF8",
                f"--pwfile={password_path}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    finally:
        password_path.unlink()
    # pg_ctl accepts shell fragments for -o. Keep paths in the config instead.
    with (root / "db" / "postgresql.conf").open("a") as config:
        config.write(
            "\nlisten_addresses = ''\nshared_buffers = '32MB'\nmax_connections = 20\n"
        )
        config.write(
            "unix_socket_directories = '" + str(root).replace("'", "''") + "'\n"
        )
        config.write(
            "port = 5432\nlog_statement = 'none'\nlog_min_error_statement = 'panic'\n"
        )
    roles = {"admin": password}
    for tenant in ("a", "b"):
        for group in ("reader", "ingestor", "evaluator", "worker"):
            roles[f"{tenant}_{group}"] = secrets.token_urlsafe(32)
    roles["unmapped"] = secrets.token_urlsafe(32)
    private_file(root / "credentials.json", json.dumps(roles))


def control(root: Path, action: str) -> None:
    if action not in ("start", "stop"):
        raise ValueError("Unsupported database control operation")
    subprocess.run(
        [
            "pg_ctl",
            "-D",
            str(root / "db"),
            "-l",
            str(root / "postgres.log"),
            "-w",
            "-t",
            "20",
            action,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def connections(root: Path, database: str = "postgres") -> dict[str, str]:
    passwords = json.loads((root / "credentials.json").read_text())
    return {
        login: make_conninfo(
            user=login,
            password=password,
            host=str(root),
            port=5432,
            dbname=database,
            connect_timeout=5,
        )
        for login, password in passwords.items()
    }


def migrate_incidents(db: psycopg.Connection) -> None:
    db.execute("SELECT pg_advisory_xact_lock(867530902)")
    if db.execute("SELECT to_regclass('aegis.incident')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "002_incident.sql").read_text()
        db.execute(cast(LiteralString, migration))


def migrate_retrieval(db: psycopg.Connection) -> None:
    migrate_incidents(db)
    if db.execute("SELECT to_regclass('aegis.passage')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "003_passage.sql").read_text()
        db.execute(cast(LiteralString, migration))


def migrate_investigation(db: psycopg.Connection) -> None:
    migrate_retrieval(db)
    if db.execute("SELECT to_regclass('aegis.investigation')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "005_investigation.sql").read_text()
        db.execute(cast(LiteralString, migration))


def migrate_reports(db: psycopg.Connection) -> None:
    migrate_investigation(db)
    if db.execute("SELECT to_regclass('aegis.offline_report')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "006_offline_report.sql").read_text()
        db.execute(cast(LiteralString, migration))


def migrate_submission(db: psycopg.Connection) -> None:
    migrate_reports(db)
    if db.execute("SELECT to_regclass('aegis.run_request')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "007_submission.sql").read_text()
        db.execute(cast(LiteralString, migration))


def migrate_registry(db: psycopg.Connection) -> None:
    migrate_submission(db)
    if db.execute("SELECT to_regclass('aegis.registry_read')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "008_registry.sql").read_text()
        db.execute(cast(LiteralString, migration))


def migrate_corpus(db: psycopg.Connection) -> None:
    migrate_registry(db)
    if db.execute("SELECT to_regclass('aegis.corpus_registration')").fetchone() == (
        None,
    ):
        migration = (ROOT / "migrations" / "009_corpus_registration.sql").read_text()
        db.execute(cast(LiteralString, migration))

    if db.execute("SELECT to_regclass('aegis.registered_corpus_scope')").fetchone() == (
        None,
    ):
        migration = (
            ROOT / "migrations" / "010_registered_corpus_scope.sql"
        ).read_text()
        db.execute(cast(LiteralString, migration))


def register_runbooks(db: psycopg.Connection, tenant: str) -> bool:
    from aegis.read_tools import CORPUS_SHA256, reviewed_passages, runbook_ids

    if tenant not in ("a", "b"):
        raise ValueError("unknown_tenant")
    with db.transaction():
        scope = db.execute(
            """SELECT tenant_id,resource_id,source_id FROM aegis.principal_scope
            WHERE login_name=%s AND tenant_id=%s FOR SHARE""",
            (tenant + "_ingestor", UUID(int=1 if tenant == "a" else 2)),
        ).fetchone()
        if scope is None:
            raise ValueError("scope_unavailable")
        created = (
            db.execute(
                """INSERT INTO aegis.corpus_registration(tenant_id,resource_id,source_id,corpus_sha256)
            VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING registered_at""",
                (*scope, CORPUS_SHA256),
            ).fetchone()
            is not None
        )
        for index, passage in enumerate(reviewed_passages()):
            document, ref = runbook_ids(scope, index, passage[1])
            existing = db.execute(
                """SELECT resource_id,source_id,passage_id,document_id,body,revision,
                offset_start,acquired_at,valid_from,valid_until,revoked_at FROM aegis.passage
                WHERE tenant_id=%s AND (passage_id=%s OR (resource_id=%s AND source_id=%s AND
                (body=%s OR (document_id=%s AND revision=%s AND offset_start=0)))) FOR SHARE""",
                (scope[0], ref, scope[1], scope[2], passage[0], document, passage[1]),
            ).fetchall()
            if existing == [(*scope[1:], ref, document, *passage, None)]:
                continue
            if existing or not created:
                raise ValueError("corpus_conflict")
            db.execute(
                """INSERT INTO aegis.passage(tenant_id,resource_id,source_id,passage_id,document_id,
                body,revision,offset_start,acquired_at,valid_from,valid_until) VALUES
                (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (*scope, ref, document, *passage),
            )
    return created


def enable_dense(db: psycopg.Connection) -> None:
    migrate_retrieval(db)
    if db.execute("SELECT to_regclass('aegis.passage_vector')").fetchone() == (None,):
        migration = (ROOT / "migrations" / "004_dense.sql").read_text()
        db.execute(cast(LiteralString, migration))


def provision(root: Path) -> None:
    """Install schema and grants atomically, once, as the cluster administrator."""
    manifest = json.loads((FIXTURE / "manifest.json").read_bytes())
    passwords = json.loads((root / "credentials.json").read_text())
    with psycopg.connect(connections(root)["admin"]) as db:
        migration = (ROOT / "migrations" / "001_foundation.sql").read_text()
        # Only the fixed, version-controlled migration is trusted SQL.
        db.execute(cast(LiteralString, migration))
        migrate_corpus(db)
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for name, password in passwords.items():
            if name == "admin":
                continue
            group = "reader" if name == "unmapped" else name.split("_")[1]
            db.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE {}").format(
                    sql.Identifier(name),
                    sql.Literal(password),
                    sql.Identifier("aegis_" + group),
                )
            )
            if name != "unmapped":
                db.execute(
                    "INSERT INTO aegis.principal_scope "
                    "(login_name, tenant_id, resource_id, source_id) VALUES (%s,%s,%s,%s)",
                    (
                        name,
                        UUID(int=1 if name.startswith("a_") else 2),
                        manifest["resource_id"],
                        manifest["source_id"],
                    ),
                )


def configure_api(root: Path) -> None:
    dsns = connections(root)
    principals = []
    for i, name in enumerate(("a", "b"), start=1):
        token = secrets.token_urlsafe(32)
        private_file(root / f"{name}.token", token)
        principals.append(
            {
                "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                "tenant_id": str(UUID(int=i)),
                "dsn": dsns[name + "_ingestor"],
                "artifact_handles": ["owned-v1"],
            }
        )
    manifest_path = FIXTURE / "manifest.json"
    (root / "partitions").mkdir(mode=0o700)
    config = {
        "store_root": str(root / "partitions"),
        "artifacts": {
            "owned-v1": {
                "manifest": str(manifest_path),
                "manifest_sha256": hashlib.sha256(
                    manifest_path.read_bytes()
                ).hexdigest(),
                "telemetry": str(FIXTURE / "telemetry.json"),
            }
        },
        "principals": principals,
    }
    private_file(root / "api.json", json.dumps(config))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["init", "start", "stop", "migrate", "dense", "runbooks"]
    )
    parser.add_argument("--tenant", choices=("a", "b"))
    args = parser.parse_args()
    action = args.action
    if (action == "runbooks") != (args.tenant is not None):
        parser.error("--tenant is required for runbooks only")
    if action == "runbooks":
        with psycopg.connect(connections(STATE)["admin"]) as db:
            created = register_runbooks(db, args.tenant)
        print("registered" if created else "already_registered")
        return
    if action in ("migrate", "dense"):
        with psycopg.connect(connections(STATE)["admin"]) as db:
            migrate_corpus(db)
            if action == "dense":
                enable_dense(db)

    elif action == "init":
        initialize(STATE)
        control(STATE, "start")
        try:
            provision(STATE)
            configure_api(STATE)
        except BaseException:
            control(STATE, "stop")
            raise
    else:
        control(STATE, action)


if __name__ == "__main__":
    main()
