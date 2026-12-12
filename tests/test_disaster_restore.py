"""Logical recovery drill. Only a disposable PostgreSQL cluster and owned partitions."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from aegis.ingestion import ingest_registered
from aegis.store import FoundationStore


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def test_atomic_recovery_point_and_tenant_reads(db_roles, tmp_path, capsys):
    info = conninfo_to_dict(db_roles["admin"])
    assert str(info["dbname"]).startswith("case_") and str(info["host"]).startswith(
        "/tmp/aegis-"
    )
    env = {
        "PATH": os.environ["PATH"],
        **{
            "PG" + k.upper(): str(info[k]) for k in ("user", "host", "port", "password")
        },
    }
    owned = Path(__file__).resolve().parents[1] / "fixtures" / "owned"
    source = tmp_path / "source"
    part = ingest_registered(
        (owned / "manifest.json").read_bytes(),
        (owned / "telemetry.json").read_bytes(),
        store_root=source,
        tenant_id=UUID(int=1),
    )
    receipt = FoundationStore(db_roles["a_ingestor"]).ingest(part)
    key = receipt["case_id"]
    original = FoundationStore(db_roles["a_reader"]).get_case(key)
    assert original and original["partition_sha256"] == part.partition_sha256
    backup = tmp_path / "snapshot"
    backup.mkdir(mode=0o700)
    dump = backup / "db.dump"
    saved = backup / "partition"
    restored = "dr_" + uuid4().hex
    with psycopg.connect(db_roles["admin"], autocommit=True) as owner:
        owner.execute("CREATE TABLE public.dr_watermark (number integer PRIMARY KEY)")
        owner.execute("INSERT INTO public.dr_watermark VALUES (1)")
        cut = perf_counter()
        subprocess.run(
            ["pg_dump", "--no-password", "-Fc", "-f", str(dump), str(info["dbname"])],
            env=env,
            check=True,
            timeout=40,
        )
        shutil.copyfile(source / part.partition_path, saved)
        pin = fingerprint(dump)
        assert fingerprint(saved) == part.partition_sha256
        owner.execute("INSERT INTO public.dr_watermark VALUES (2)")
        failure = perf_counter()
        assert fingerprint(dump) == pin
        owner.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(restored)
            )
        )
        try:
            subprocess.run(
                [
                    "pg_restore",
                    "--no-password",
                    "--single-transaction",
                    "--exit-on-error",
                    "-d",
                    restored,
                    str(dump),
                ],
                env=env,
                check=True,
                timeout=40,
            )
            recovered = tmp_path / "restored" / part.partition_path
            recovered.parent.mkdir(mode=0o700, parents=True)
            shutil.copyfile(saved, recovered)
            assert fingerprint(recovered) == part.partition_sha256
            dsns = {k: make_conninfo(d, dbname=restored) for k, d in db_roles.items()}
            with psycopg.connect(dsns["admin"]) as db:
                assert db.execute(
                    "SELECT number FROM public.dr_watermark"
                ).fetchall() == [(1,)]
            assert FoundationStore(dsns["a_reader"]).get_case(key) == original
            assert FoundationStore(dsns["b_reader"]).get_case(key) is None
            with (
                psycopg.connect(dsns["a_reader"]) as reader,
                pytest.raises(psycopg.errors.InsufficientPrivilege),
            ):
                reader.execute("SET ROLE b_ingestor")
            assert FoundationStore(dsns["a_ingestor"]).ingest(part)["replayed"]
            duration = perf_counter() - failure
            with capsys.disabled():
                print(
                    f"DR_SAMPLE snapshot_age_ms={(failure - cut) * 1000:.2f} recovery_ms={duration * 1000:.2f} lost_markers=1"
                )
        finally:
            owner.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(restored)))
