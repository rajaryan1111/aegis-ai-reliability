from html import unescape
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from research.experiments.p4.demo import call, minute, run, scenario
from research.experiments.p5.operator import create_app


def test_viewer_scope_and_immutable_history(cluster):
    with scenario(cluster) as s:
        t, d, admin, users = s
        with TestClient(
            create_app(d["viewer"], "only-for-this-test"), base_url="http://localhost"
        ) as client:
            path = f"/targets/{t}"
            assert client.get(path).status_code == 401
            assert client.get(path, auth=("viewer", "wrong")).status_code == 401
            client.auth = ("viewer", "only-for-this-test")
            assert path in client.get("/").text
            for m in range(6):
                minute(s, m, m < 5)
            k = call(d, "investigator", "propose", t)[0]
            _, sha, _ = call(d, "approver", "review", k)
            call(d, "approver", "decide", k, sha, True)
            call(d, "runner", "dispatch", k)
            call(d, "officer", "reconcile", k)
            for m in range(6, 9):
                minute(s, m)
            call(d, "observer", "verdict", k)
            report = client.get(path)
            assert (
                report.status_code == 200
                and report.headers["cache-control"] == "no-store"
            )
            for label in (
                "Offline simulation",
                "RESOLVED",
                "TARGET_COMMIT",
                "Observer evidence",
                sha,
                users["observer"],
            ):
                assert label in report.text
            assert (
                client.get(path, headers={"Sec-Fetch-Site": "cross-site"}).status_code
                == 403
            )
            assert client.post(path).status_code == 405
            with (
                pytest.raises(psycopg.errors.InsufficientPrivilege),
                psycopg.connect(d["viewer"]) as db,
            ):
                db.execute("SELECT p4.dispatch(%s)", (k,))
            with (
                pytest.raises(psycopg.errors.InsufficientPrivilege),
                psycopg.connect(d["viewer"]) as db,
            ):
                db.execute("SELECT * FROM p4.audit")
            foreign = uuid4()
            admin.execute(
                "insert into p4.target(id,tenant,incident) values(%s,%s,%s)",
                (foreign, uuid4(), uuid4()),
            )
            assert str(foreign) not in client.get("/").text
            assert client.get(f"/targets/{foreign}").status_code == 404
            assert (
                client.get(path, headers={"host": "example.invalid"}).status_code == 400
            )
            admin.execute("delete from p4.member where login=%s", (users["viewer"],))
            assert (
                client.get(path).status_code == 404 and path not in client.get("/").text
            )


def test_unhealthy_fixture_and_declined_rollback_are_visible(cluster, monkeypatch):
    with scenario(cluster) as s:
        answers = iter(["APPROVE", "DECLINE"])
        monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
        run(s, True)
        with TestClient(
            create_app(s[1]["viewer"], "temporary"), base_url="http://localhost"
        ) as client:
            response = client.get(f"/targets/{s[0]}", auth=("viewer", "temporary"))
            assert response.status_code == 200
            body = unescape(response.text)
            assert "MANUAL" in body and "DECLINED" in body and "TARGET_COMMIT" in body
            assert "Generation 2" in body


def test_keyboard_navigation_with_existing_chrome(cluster):
    import os
    import secrets
    import socket
    import subprocess
    import threading
    import time
    from pathlib import Path

    import uvicorn

    if not all(os.getenv(key) for key in ("AEGIS_PLAYWRIGHT", "AEGIS_TEST_CHROME")):
        pytest.skip("optional installed Chrome and Playwright profile")
    with scenario(cluster) as s, socket.socket() as sock:
        target, dsns, _, _ = s
        for m in range(6):
            minute(s, m, m < 5)
        proposal = call(dsns, "investigator", "propose", target)[0]
        _, digest, _ = call(dsns, "approver", "review", proposal)
        call(dsns, "approver", "decide", proposal, digest, True)
        call(dsns, "runner", "dispatch", proposal)
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        password = secrets.token_urlsafe()
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(s[1]["viewer"], password),
                access_log=False,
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
            script = (
                Path(__file__).resolve().parents[1]
                / "research/experiments/p5/keyboard.cjs"
            )
            subprocess.run(
                ["node", str(script), f"http://127.0.0.1:{sock.getsockname()[1]}"],
                env={**os.environ, "AEGIS_TEST_VIEW_PASSWORD": password},
                check=True,
                timeout=45,
            )
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            assert not worker.is_alive()
