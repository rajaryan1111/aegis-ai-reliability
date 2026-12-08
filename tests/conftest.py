"""A private local cluster, with a pristine database for each integration test."""

import tempfile
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from aegis.lab import connections, control, initialize, provision


@pytest.fixture(scope="session")
def cluster() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="aegis-", dir="/tmp") as tmp:
        root = Path(tmp) / "lab"
        initialize(root)
        control(root, "start")
        try:
            provision(root)
            yield root
        finally:
            control(root, "stop")


@pytest.fixture
def db_roles(cluster: Path, request: pytest.FixtureRequest) -> Iterator[dict[str, str]]:
    name = "case_" + uuid4().hex
    with psycopg.connect(
        connections(cluster, "template1")["admin"], autocommit=True
    ) as db:
        db.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                sql.Identifier(name),
                sql.Identifier(getattr(request, "param", "postgres")),
            )
        )
        try:
            yield connections(cluster, name)
        finally:
            db.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )
