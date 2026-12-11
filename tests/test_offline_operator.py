from html import unescape
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from research.experiments.p4.demo import call, minute, run, scenario
from research.experiments.p5.consent import create_review_app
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
    from contextlib import contextmanager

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

    script = (
        Path(__file__).resolve().parents[1] / "research/experiments/p5/keyboard.cjs"
    )
    password, secret = secrets.token_urlsafe(), secrets.token_urlsafe()
    with scenario(cluster) as s:
        target, dsns, _, _ = s
        for m in range(6):
            minute(s, m, m < 5)
        proposal = call(dsns, "investigator", "propose", target)[0]
        results = []
        with serve(lambda _: create_app(dsns["viewer"], password)) as viewer:
            with serve(
                lambda origin: create_review_app(
                    dsns["approver"], proposal, secret, origin, results.append
                )
            ) as approver:
                subprocess.run(
                    ["node", str(script), viewer, approver],
                    env={
                        **os.environ,
                        "AEGIS_TEST_VIEW_PASSWORD": password,
                        "AEGIS_TEST_REVIEW_PASSWORD": secret,
                    },
                    check=True,
                    timeout=45,
                )
            assert results == ["QUEUED"]
            call(dsns, "runner", "dispatch", proposal)
            call(dsns, "officer", "reconcile", proposal)
            for m in range(6, 9):
                minute(s, m)
            assert call(dsns, "observer", "verdict", proposal)[0] == "RESOLVED"
            subprocess.run(
                ["node", str(script), viewer],
                env={**os.environ, "AEGIS_TEST_VIEW_PASSWORD": password},
                check=True,
                timeout=45,
            )


def test_investigation_uses_scoped_observations(cluster):
    with (
        scenario(cluster) as s,
        TestClient(
            create_app(s[1]["viewer"], "temporary"), base_url="http://localhost"
        ) as client,
    ):
        client.auth = ("viewer", "temporary")
        target, dsns, admin, _ = s
        path = f"/targets/{target}"
        assert "No observations" in client.get(path).text
        for m in range(6):
            minute(s, m, m < 5)
        html = client.get(path).text
        for value in (
            "Incident timeline",
            "5 of 100",
            "250 ms",
            "100 ms",
            "Cause unconfirmed",
            "#minute-1-5",
        ):
            assert value in html
        proposal = call(dsns, "investigator", "propose", target)[0]
        _, digest, _ = call(dsns, "approver", "review", proposal)
        call(dsns, "approver", "decide", proposal, digest, True)
        call(dsns, "runner", "dispatch", proposal)
        html = client.get(path).text
        assert "Stale observations" in html and "Reconcile" in html
        admin.execute("UPDATE p4.target SET tick=7 WHERE id=%s", (target,))
        assert "Stale observations" in client.get(path).text
        admin.execute("DROP FUNCTION p4.case_history(uuid)")
        response = client.get(path)
        assert response.status_code == 503 and "unavailable" in response.text
        assert (
            "psycopg" not in response.text
            and "no-store" in response.headers["cache-control"]
        )


@pytest.mark.parametrize(
    ("choice", "outcome"), [("approve", "QUEUED"), ("decline", "MANUAL")]
)
def test_review_requires_fresh_exact_consent(cluster, choice, outcome):
    import re

    with scenario(cluster) as s:
        t, d, admin, users = s
        for m in range(6):
            minute(s, m, m < 5)
        k = call(d, "investigator", "propose", t)[0]
        _, digest, _ = call(d, "approver", "review", k)
        origin = "https://127.0.0.1:8766"
        results = []
        with pytest.raises(ValueError, match="approver login"):
            create_review_app(d["viewer"], k, "review-only", origin, results.append)
        app = create_review_app(d["approver"], k, "review-only", origin, results.append)
        with TestClient(app, base_url=origin) as client:
            assert client.get("/", auth=("viewer", "review-only")).status_code == 401
            client.auth = ("approver", "review-only")
            response = client.get("/")
            assert digest in response.text and str(k) in response.text
            assert "Secure" in response.headers["set-cookie"]
            match = re.search('name="csrf" value="([^"]+)"', response.text)
            assert match
            fields = {
                "csrf": match[1],
                "digest": digest,
                "password": "review-only",
                "decision": choice,
            }
            assert client.post("/", data=fields).status_code == 403
            client.headers.update({"origin": origin})
            with TestClient(app, base_url=origin, headers={"origin": origin}) as other:
                other.auth = ("approver", "review-only")
                assert other.get("/").status_code == 200
                assert other.post("/", data=fields).status_code == 403
            assert (
                client.post("/", data=fields | {"password": "a" * 2050}).status_code
                == 413
            )
            for patch in (
                {"csrf": "bad"},
                {"password": "bad"},
                {"digest": "f" * 64},
                {"decision": "other"},
                {"target": str(t)},
            ):
                assert client.post("/", data=fields | patch).status_code in (
                    400,
                    403,
                    409,
                )
            assert not results
            assert call(d, "approver", "review", k)[2] == "AWAITING_APPROVAL"
            assert client.post("/", data=fields).status_code == 200
            assert results == [outcome]
            assert client.post("/", data=fields).status_code == 409
            assert results == [outcome]
            assert admin.execute("select count(*) from p4.outbox").fetchone() == (
                int(choice == "approve"),
            )
            assert admin.execute("select count(*) from p4.receipt").fetchone() == (0,)
            admin.execute("delete from p4.member where login=%s", (users["approver"],))
            assert client.get("/").status_code == 404
            assert client.post("/", data=fields).status_code == 404


def test_expired_proposal_and_inert_evidence(cluster):
    with scenario(cluster) as s:
        t, d, admin, _ = s
        for m in range(6):
            minute(s, m, m < 5)
        k = call(d, "investigator", "propose", t)[0]
        origin = "https://127.0.0.1:8766"
        admin.execute(
            "UPDATE p4.proposal SET envelope=jsonb_set(envelope,'{expires_epoch}','0'::jsonb)"
        )
        admin.execute("UPDATE p4.proposal SET digest=p4.digest(envelope)")
        admin.execute(
            "UPDATE p4.sample SET observer='<script>alert(1)</script>' WHERE minute=5"
        )
        with TestClient(create_app(d["viewer"], "temp"), base_url=origin) as viewer:
            html = viewer.get(f"/targets/{t}", auth=("viewer", "temp")).text
            assert "Stale proposal" in html
            assert "&lt;script&gt;" in html and "<script>" not in html
        app = create_review_app(d["approver"], k, "review-only", origin, pytest.fail)
        with TestClient(app, base_url=origin) as client:
            assert client.get("/", auth=("approver", "review-only")).status_code == 409


def test_unbuilt_ui_preserves_html_view(cluster, tmp_path, monkeypatch):
    from research.experiments.p5 import operator

    monkeypatch.setattr(operator, "__file__", str(tmp_path / "operator.py"))
    with (
        scenario(cluster) as (target, users, _, _),
        TestClient(
            create_app(users["viewer"], "local"), base_url="http://localhost"
        ) as client,
    ):
        client.auth = ("viewer", "local")
        response = client.get(f"/targets/{target}")
        assert response.status_code == 200 and "Recorded transitions" in response.text
        assert "/assets/explorer.js" not in response.text
        assert client.get("/assets/explorer.js").status_code == 404
