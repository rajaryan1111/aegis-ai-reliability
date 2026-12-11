"""Synthetic contract tests for publishing a guest journal to a scoped viewer."""

import hashlib
import json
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


def keyboard_walkthrough(directory, sha, events, serve):
    import os
    import secrets
    import subprocess
    from pathlib import Path

    if not all(os.getenv(k) for k in ("AEGIS_PLAYWRIGHT", "AEGIS_TEST_CHROME")):
        pytest.skip("optional installed Chrome and Playwright profile")
    password = secrets.token_urlsafe()
    script = (
        Path(__file__).resolve().parents[1] / "research/experiments/p5/keyboard.cjs"
    )
    with serve(
        lambda _: create_guest_app(directory, password, checkpoint=sha)
    ) as origin:
        subprocess.run(
            ["node", str(script), origin, "guest", json.dumps(events), sha],
            env={**os.environ, "AEGIS_TEST_VIEW_PASSWORD": password},
            check=True,
            timeout=45,
        )


def test_guest_trial_keyboard_with_installed_chrome(tmp_path, serve):
    scope, directory, _, raw, register = setup_trial(tmp_path)
    proposal = json.loads(raw)["data"]["grant"]["proposal"]
    raw = append(
        raw, scope, "DISPATCH_INTENT", {"proposal": proposal, "digest": "0" * 64}
    )
    register(raw)
    keyboard_walkthrough(
        directory,
        hashlib.sha256(raw).hexdigest(),
        ["PROPOSED", "DISPATCH_INTENT"],
        serve,
    )


def test_published_native_history_in_chrome(serve):
    """Opt-in read-only verification of an explicitly identified local publication."""
    import os
    from pathlib import Path

    path = os.environ.get("AEGIS_TEST_GUEST_PUBLICATION")
    if not path:
        pytest.skip("requires a published native trial and trusted checkpoint")
    sha = os.environ["AEGIS_TEST_GUEST_SHA256"]
    events = os.environ["AEGIS_TEST_GUEST_EVENTS"].split(",")
    keyboard_walkthrough(Path(path), sha, events, serve)


def test_operator_reads_native_guest_journal(tmp_path):
    from research.experiments.p4.live_approval import Journal

    scope = {k: str(uuid4()) for k in SCOPE}
    writer = Journal(tmp_path, scope)
    writer.add("DECLINED", proposal=str(uuid4()))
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
        assert "DECLINED" in response.text
        assert "RESOLVED" not in response.text


def test_registration_revoked_during_render(tmp_path, monkeypatch):
    from research.experiments.p5 import operator

    scope, directory, _, _, _ = setup_trial(tmp_path)
    render = operator.guest_detail

    def revoke(*args):
        response = render(*args)
        (directory / HEAD).unlink()
        return response

    monkeypatch.setattr(operator, "guest_detail", revoke)
    with TestClient(
        create_guest_app(directory, "test-session"), base_url="http://localhost"
    ) as client:
        response = client.get(
            f"/targets/{scope['target']}", auth=("viewer", "test-session")
        )
        assert response.status_code == 404
        assert scope["incident"] not in response.text


def test_genuine_older_registration_cannot_replace_observed_history(tmp_path):
    scope, directory, _, raw, register = setup_trial(tmp_path)
    old = (directory / HEAD).read_bytes()
    old_hash = hashlib.sha256(raw).hexdigest()
    more = append(raw, scope, "DISPATCH_INTENT", {"proposal": str(uuid4())})
    register(more)
    current = hashlib.sha256(more).hexdigest()
    path = f"/targets/{scope['target']}"
    auth = ("viewer", "session")
    with TestClient(
        create_guest_app(directory, "session", checkpoint=old_hash),
        base_url="http://localhost",
    ) as client:
        assert current in client.get(path, auth=auth).text
        (directory / HEAD).write_bytes(old)
        assert client.get(path, auth=auth).status_code == 404
    with pytest.raises(ValueError, match="trusted checkpoint"):
        create_guest_app(directory, "session", checkpoint=current)


def test_auditor_signature_is_specific_to_one_snapshot(tmp_path):
    import subprocess

    from research.experiments.p5.guest_view import verify_signed_checkpoint

    scope, directory, _, raw, register = setup_trial(tmp_path)
    key = tmp_path / "test-auditor"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
    )
    signers = tmp_path / "public-signers"
    signers.write_text("aegis-auditor " + key.with_suffix(".pub").read_text())
    signature = tmp_path / "checkpoint.sig"
    signature.write_bytes(
        subprocess.check_output(
            ["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", "aegis-native-audit-v1"],
            input=raw,
        )
    )
    verify_signed_checkpoint(
        directory, hashlib.sha256(raw).hexdigest(), signers, signature
    )
    newer = append(raw, scope, "DECLINED", {"proposal": str(uuid4())})
    register(newer)
    with pytest.raises(subprocess.CalledProcessError):
        verify_signed_checkpoint(
            directory, hashlib.sha256(newer).hexdigest(), signers, signature
        )


def test_checkpoint_trace_excludes_canary_and_records_only_observed_usage(tmp_path):
    from research.experiments.p5.guest_view import registration, snapshot
    from research.experiments.p5.native_trace import trace

    scope, directory, _, raw, register = setup_trial(tmp_path)
    marker = "PRIVATE_TRACE_CANARY"
    window = {
        "start_ns": 1,
        "end_ns": 2,
        "generation": 1,
        "requests": 60,
        "errors": 3,
        "guard": 0,
        "p95_ms": 35,
        "raw_payload": marker,
    }
    register(
        append(raw, scope, "HEALTH_WINDOW", {"window": window, "signature": marker})
    )
    _, rows = snapshot(directory, registration(directory))
    report = trace(rows)
    encoded = json.dumps(report)
    assert marker not in encoded and scope["tenant"] not in encoded
    a, b = report["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert a["traceId"] == b["traceId"] and a["spanId"] != b["spanId"]
    assert b["startTimeUnixNano"] == "1" and b["endTimeUnixNano"] == "2"
    assert {"key": "aegis.requests", "value": {"intValue": "60"}} in b["attributes"]
    with pytest.raises(ValueError, match="unregistered"):
        trace([dict(rows[0], event=marker)])
