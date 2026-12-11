"""Synthetic contract tests for publishing a guest journal to a scoped viewer."""

import hashlib
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from research.experiments.p4.target_store import canonical
from research.experiments.p5.guest_view import (
    HEAD,
    SCOPE,
    journal,
    publish,
    registration,
)
from research.experiments.p5.operator import create_guest_app


def append(raw, scope, event, data):
    import json

    lines = raw.splitlines()
    previous = json.loads(lines[-1])["hash"] if lines else "0" * 64
    body = {
        **scope,
        "seq": len(lines) + 1,
        "at_ns": 100 + len(lines),
        "event": event,
        "data": data,
        "previous": previous,
    }
    return (
        raw
        + canonical({**body, "hash": hashlib.sha256(canonical(body)).hexdigest()})
        + b"\n"
    )


def setup_trial(tmp_path):
    scope = {k: str(uuid4()) for k in SCOPE}
    directory, source = tmp_path / "viewer", tmp_path / "audit.jsonl"
    raw = append(
        b"",
        scope,
        "PROPOSED",
        {
            "grant": {
                **scope,
                "proposal": str(uuid4()),
                "operation": "set_demo_fault",
                "nonce": "private-test-value",
            }
        },
    )

    def register(data):
        source.write_bytes(data)
        source.chmod(0o600)
        publish(directory, source, scope, hashlib.sha256(data).hexdigest())

    register(raw)
    return scope, directory, source, raw, register


def test_trial_snapshot_authentication_updates_and_revocation(tmp_path):
    scope, directory, _source, raw, register = setup_trial(tmp_path)
    path = f"/targets/{scope['target']}"
    with TestClient(
        create_guest_app(directory, "test-session"), base_url="http://localhost"
    ) as client:
        assert client.get(path).status_code == 401
        assert client.get("/", auth=("viewer", "invalid")).status_code == 401
        client.auth = ("viewer", "test-session")
        assert path in client.get("/").text
        response = client.get(path)
        assert (
            response.status_code == 200
            and response.headers["cache-control"] == "no-store"
        )
        for visible in (
            "Guest trial snapshot",
            "PROPOSED",
            scope["incident"],
            "set_demo_fault",
        ):
            assert visible in response.text
        for absent in ("Offline simulation", "RESOLVED", "private-test-value"):
            assert absent not in response.text
        assert client.post(path).status_code == 405
        assert (
            client.get(path, headers={"Sec-Fetch-Site": "cross-site"}).status_code
            == 403
        )
        assert client.get(f"/targets/{uuid4()}").status_code == 404
        more = append(
            raw,
            scope,
            "MANUAL",
            {
                "reason": "synthetic <test>",
                "windows": [{**scope, "requests": 60, "errors": 2}],
            },
        )
        register(more)
        history = client.get(path).text
        assert (
            "MANUAL" in history
            and "Requests 60, Errors 2" in history
            and "&lt;test&gt;" in history
        )
        with pytest.raises(ValueError, match="extend"):
            register(raw)
        (directory / HEAD).unlink()
        assert client.get("/").status_code == 404
        register(more)
        assert client.get(path).status_code == 404


def test_rejects_foreign_entries_broken_chain_and_insecure_files(tmp_path):
    scope, directory, source, raw, register = setup_trial(tmp_path)
    for foreign in [
        {**scope, "incident": str(uuid4())},
        {**scope, "tenant": str(uuid4())},
    ]:
        with pytest.raises(ValueError, match="scope|outside"):
            register(append(raw, scope, "RECEIPT", {"receipt": foreign}))
    broken = raw.replace(b"PROPOSED", b"APPROVED")
    with pytest.raises(ValueError, match="chain"):
        register(broken)
    with pytest.raises(ValueError, match="digest"):
        journal(raw, scope, "f" * 64)
    with pytest.raises(ValueError, match="entry"):
        register(raw.rstrip())
    client = TestClient(
        create_guest_app(directory, "test-session"),
        base_url="http://localhost",
    )
    client.auth = ("viewer", "test-session")
    pinned = directory / registration(directory)["sha256"]
    pinned.write_bytes(broken)
    assert client.get("/").status_code == 404
    pinned.unlink()
    pinned.symlink_to(source)
    assert client.get("/").status_code == 404
    source.chmod(0o644)
    with pytest.raises(OSError, match="insecure"):
        publish(directory, source, scope, hashlib.sha256(raw).hexdigest())


def test_guest_trial_keyboard_with_installed_chrome(tmp_path, serve):
    import os
    import secrets
    import subprocess
    from pathlib import Path

    if not all(os.getenv(k) for k in ("AEGIS_PLAYWRIGHT", "AEGIS_TEST_CHROME")):
        pytest.skip("optional installed Chrome and Playwright profile")
    _, directory, _, _, _ = setup_trial(tmp_path)
    password = secrets.token_urlsafe()
    script = (
        Path(__file__).resolve().parents[1] / "research/experiments/p5/keyboard.cjs"
    )
    with serve(lambda _: create_guest_app(directory, password)) as origin:
        subprocess.run(
            ["node", str(script), origin, "guest"],
            env={**os.environ, "AEGIS_TEST_VIEW_PASSWORD": password},
            check=True,
            timeout=45,
        )


def test_operator_reads_native_guest_journal(tmp_path):
    from research.experiments.p4.live_approval import Journal

    scope = {k: str(uuid4()) for k in SCOPE}
    writer = Journal(tmp_path, scope)
    writer.add("DISPATCH_INTENT", proposal=str(uuid4()), digest="0" * 64)
    digest = hashlib.sha256(writer.path.read_bytes()).hexdigest()
    directory = tmp_path / "publications"
    publish(directory, writer.path, scope, digest)
    with TestClient(
        create_guest_app(directory, "private-test"), base_url="http://localhost"
    ) as client:
        response = client.get(
            f"/targets/{scope['target']}", auth=("viewer", "private-test")
        )
        assert response.status_code == 200
        assert "DISPATCH_INTENT" in response.text
        assert "RESOLVED" not in response.text
