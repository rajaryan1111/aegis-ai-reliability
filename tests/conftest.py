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


@pytest.fixture
def change_scope_after(db_roles, monkeypatch):
    """Commit a grant change after the selected read has produced its result."""

    def install(module, name, login, change):
        read = getattr(module, name)

        def changed(*args, **kwargs):
            result = read(*args, **kwargs)
            with psycopg.connect(db_roles["admin"]) as db:
                if change == "revoke":
                    db.execute(
                        "DELETE FROM aegis.principal_scope WHERE login_name=%s",
                        (login,),
                    )
                else:
                    db.execute(
                        "UPDATE aegis.principal_scope SET resource_id=%s WHERE login_name=%s",
                        (uuid4(), login),
                    )
            return result

        monkeypatch.setattr(module, name, changed)

    return install


@pytest.fixture
def graded_incident(db_roles, tmp_path, monkeypatch):
    import hashlib

    from test_grading_packet import packet
    from test_retrieval import seed_incident

    from aegis.lab import register_runbooks
    from aegis.read_tools import reviewed_passages
    from aegis.store import FoundationStore
    from research.experiments.p3 import freeze_grades as intake

    incident = seed_incident(db_roles, "a", tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        assert register_runbooks(db, "a")
    reader = FoundationStore(db_roles["a_reader"])
    rows = []
    rated = []
    for qid, query in [("t1", "DBQ-417"), ("t2", "Zzzsyntheticterm")]:
        for body, *_ in reviewed_passages():
            row = [qid, query, hashlib.sha256(body.encode()).hexdigest(), body]
            rows.append([*row, ""])
            rated.append([*row, "2" if qid == "t1" and "DBQ-417" in body else "0"])
    blank = tmp_path / "template.csv"
    blank.write_bytes(packet(rows))
    monkeypatch.setattr(intake, "TEMPLATE", blank)
    monkeypatch.setattr(
        intake, "TEMPLATE_SHA256", hashlib.sha256(blank.read_bytes()).hexdigest()
    )
    submitted = tmp_path / "submission.csv"
    submitted.write_bytes(packet(rated))
    receipt = intake.freeze(submitted, tmp_path)
    return incident, reader, receipt["grades_sha256"]


@pytest.fixture
def serve():
    import socket
    import threading
    import time
    from contextlib import contextmanager

    import uvicorn

    @contextmanager
    def serve(factory):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
            server = uvicorn.Server(
                uvicorn.Config(
                    factory(origin),
                    access_log=False,
                    proxy_headers=False,
                    log_level="warning",
                )
            )
            worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
            worker.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(0.05)
                assert server.started
                yield origin
            finally:
                server.should_exit = True
                worker.join(timeout=10)
                assert not worker.is_alive()

    return serve
