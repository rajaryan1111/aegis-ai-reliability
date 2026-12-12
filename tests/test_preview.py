"""The protected viewer has fixed synthetic and aggregate scopes and no effect surface."""

import json

import pytest

from research.experiments.p5.ui.api.replay import app


@pytest.fixture(autouse=True)
def cold_instance(monkeypatch):
    from research.experiments.p5.ui.api import replay

    monkeypatch.setattr(replay, "recent", [])
    replay.payload.cache_clear()
    yield
    replay.payload.cache_clear()


def request(query="", method="GET", **options):
    status = []
    headers = {}

    def start(code, pairs):
        status.append(int(code[:3]))
        headers.update(pairs)

    body = b"".join(
        app(dict(REQUEST_METHOD=method, QUERY_STRING=query, **options), start)
    )
    assert "Access-Control-Allow-Origin" not in headers
    assert headers["Cache-Control"] == "no-store"
    return status[0], json.loads(body)


@pytest.mark.parametrize(
    "query",
    [
        "case=private",
        "tenant=1",
        "case=cart&case=cart",
        "case=cart&step=0",
        "case=cart&step=99",
        "a" * 300,
    ],
)
def test_invalid_scope(query):
    assert request(query)[0] == 400


def test_boundary():
    assert request(method="POST")[0] == 405
    assert request(HTTP_SEC_FETCH_SITE="cross-site")[0] == 403
    assert request("health=1")[1]["status"] == "ok"


def test_causal_replay():
    before = request("case=cart&step=4")[1]
    after = request("case=cart&step=9")[1]
    assert not before["alerts"]
    assert after["alerts"] and after["ranking"][0]["service"] == "cart"
    assert after["series"]["cart"][:4] == before["series"]["cart"]
    assert request("case=cart&step=9")[1] == after
    assert not request("case=steady")[1]["alerts"]
    assert request("case=checkout")[1]["ranking"][0]["service"] == "checkout"
    assert after["inference"] == "disabled"
    assert "tenant" not in json.dumps(after)


def test_replay_failure_is_sanitized(monkeypatch):
    from research.experiments.p5.ui.api import replay

    def failed(*_):
        raise ValueError("private diagnostic")

    monkeypatch.setattr(replay, "analyze", failed)
    assert request() == (503, {"error": "Replay unavailable"})
    monkeypatch.setattr(replay, "admitted", lambda: False)
    assert request()[0] == 429


@pytest.mark.parametrize(
    ("case", "first", "last"),
    [("checkout", 7, 10), ("cart", 6, 9), ("steady", None, None)],
)
def test_all_replay_minutes(case, first, last):
    for minute in range(1, 13):
        status, result = request(f"case={case}&step={minute}")
        assert status == 200 and result["step"] == minute
        assert set(result["series"]) == {"checkout", "cart", "payments", "gateway"}
        assert all(len(values) == minute for values in result["series"].values())
        expected = (
            []
            if first is None or minute < first
            else [{"service": case, "minute": first}]
        )
        assert result["alerts"] == expected
        active = [
            key
            for key, values in result["series"].items()
            if values[-1][0] > result["limit"]
        ]
        if first is not None and first <= minute <= last:
            assert active == [case] and result["ranking"][0]["service"] == case
        else:
            assert active == []


def test_instance_limit_recovers(monkeypatch):
    from research.experiments.p5.ui.api import replay

    monkeypatch.setattr(replay, "recent", [5.0] * 180)
    monkeypatch.setattr(replay, "monotonic", lambda: 64.9)
    assert request()[0] == 429
    monkeypatch.setattr(replay, "monotonic", lambda: 65)
    assert request()[0] == 200


def test_readiness_checks_computation_and_fails_closed(monkeypatch, capsys):
    from research.experiments.p5.ui.api import replay

    assert request("ready=1") == (
        200,
        {"status": "ready", "profile": "synthetic-replay"},
    )
    monkeypatch.setattr(replay, "rank", lambda *_: [])
    assert request("ready=1")[0] == 503
    assert request("health=1")[0] == 200
    monkeypatch.setattr(
        replay, "rank", lambda *_: (_ for _ in ()).throw(OSError("private path"))
    )
    assert request("case=cart")[0] == 503
    diagnostic = capsys.readouterr().err
    assert "replay_unavailable" in diagnostic
    assert "private path" not in diagnostic and "cart" not in diagnostic


def test_origin_and_retry_headers(monkeypatch):
    from research.experiments.p5.ui.api import replay

    assert request(HTTP_SEC_FETCH_SITE="same-site")[0] == 403
    assert request(HTTP_SEC_FETCH_SITE="same-origin")[0] == 200
    assert request("ready=1&case=cart")[0] == 400
    headers = {}
    monkeypatch.setattr(replay, "admitted", lambda: False)
    app({"REQUEST_METHOD": "GET"}, lambda code, h: headers.update(h))
    assert headers["Retry-After"] == "60"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"


@pytest.mark.parametrize("origin", ["cross-site", "same-site"])
def test_authenticated_probe_navigation_after_edge_redirect(origin):
    nav = {
        "HTTP_SEC_FETCH_SITE": origin,
        "HTTP_SEC_FETCH_MODE": "navigate",
        "HTTP_SEC_FETCH_DEST": "document",
    }
    for probe in ("health=1", "ready=1"):
        assert request(probe, **nav)[0] == 200
        assert request(probe, **{**nav, "HTTP_SEC_FETCH_MODE": "cors"})[0] == 403
        assert request(probe, **{**nav, "HTTP_SEC_FETCH_DEST": "iframe"})[0] == 403
    assert request("case=checkout", **nav)[0] == 403
    assert request("health=1&case=checkout", **nav)[0] == 403
    assert request("health=1", method="POST", **nav)[0] == 405


def test_trace_is_generated_and_bounded(monkeypatch, capsys):
    from uuid import UUID

    from research.experiments.p5.ui.api import replay

    monkeypatch.setattr(replay, "recent", [])
    identifiers = set()
    for query, status, route in (
        ("health=1", 200, "health"),
        ("ready=1", 200, "ready"),
        ("case=secret", 400, "replay"),
        ("step=8", 200, "replay"),
    ):
        headers = {}
        env = {
            "REQUEST_METHOD": "GET",
            "QUERY_STRING": query,
            "HTTP_X_REQUEST_ID": "secret",
            "HTTP_COOKIE": "secret",
            "HTTP_AUTHORIZATION": "secret",
        }
        app(env, lambda _, pairs, out=headers: out.update(pairs))
        record = json.loads(capsys.readouterr().err)
        key = headers["X-Request-ID"]
        assert UUID(key).version == 4 and key not in identifiers
        identifiers.add(key)
        assert record["duration_ms"] >= 0
        assert headers["Server-Timing"] == f"app;dur={record['duration_ms']}"
        assert record == {
            "request_id": key,
            "event": "replay_request",
            "route": route,
            "status": status,
            "duration_ms": record["duration_ms"],
        }


def test_saturation_keeps_liveness_and_recovers(monkeypatch, capsys):
    from concurrent.futures import ThreadPoolExecutor
    from threading import BoundedSemaphore

    from research.experiments.p5.ui.api import replay

    slots = BoundedSemaphore(1)
    monkeypatch.setattr(replay, "capacity", slots)
    with slots, ThreadPoolExecutor(max_workers=2) as pool:
        headers = {}
        future = pool.submit(
            app,
            {"REQUEST_METHOD": "GET", "QUERY_STRING": "ready=1"},
            lambda _, pairs: headers.update(pairs),
        )
        assert request("health=1")[0] == 200
        assert b"unavailable" in future.result(timeout=2)[0]
        assert headers["Retry-After"] == "1"
    assert request("ready=1")[0] == 200
    with monkeypatch.context() as fault:
        fault.setattr(
            replay, "analyze", lambda *_: (_ for _ in ()).throw(ValueError("secret"))
        )
        assert request()[0] == 503
    assert request()[0] == 200
    events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert sorted(e["event"] for e in events if e["status"] == 503) == [
        "replay_busy",
        "replay_unavailable",
    ]


def test_replay_survives_unavailable_log(monkeypatch):
    from research.experiments.p5.ui.api import replay

    class Closed:
        def write(self, message):
            raise OSError("log sink failed")

    with monkeypatch.context() as patch:
        patch.setattr(replay.sys, "stderr", Closed())
        result = request("ready=1")
    assert result[0] == 200 and result[1]["status"] == "ready"


def test_release_sandbox_and_import_boundary():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    ui = root / "research/experiments/p5/ui"
    config = json.loads((ui / "vercel.json").read_text())
    assert config["functions"] == {"api/replay.py": {"maxDuration": 10}}
    assert len(config["headers"]) == 1 and config["headers"][0]["source"] == "/(.*)"
    headers = {item["key"]: item["value"] for item in config["headers"][0]["headers"]}
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers["X-Frame-Options"] == "DENY"
    policy = {s.strip() for s in headers["Content-Security-Policy"].split(";")}
    assert policy == {
        "default-src 'none'",
        "style-src 'self'",
        "script-src 'self'",
        "connect-src 'self'",
        "img-src 'self' data:",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'none'",
    }
    allowed = {
        "bisect",
        "functools",
        "collections",
        "collections.abc",
        "dataclasses",
        "datetime",
        "statistics",
        "aegis.detection",
        "math",
        "json",
        "sys",
        "threading",
        "time",
        "typing",
        "urllib.parse",
        "uuid",
    }
    for file in (
        ui / "api/replay.py",
        root / "aegis/detection.py",
        root / "aegis/__init__.py",
    ):
        for node in ast.walk(ast.parse(file.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert node.level == 0 and node.module in allowed
            if isinstance(node, ast.Import):
                assert all(alias.name in allowed for alias in node.names)


def test_only_successful_public_payloads_reused(monkeypatch):
    from research.experiments.p5.ui.api import replay

    assert request("case=checkout&step=8")[0] == 200
    assert request("step=8&case=checkout")[0] == 200
    assert replay.payload.cache_info().hits == 1
    assert request("case=checkout&step=8", HTTP_SEC_FETCH_SITE="cross-site")[0] == 403
    assert request("step=8&tenant=x")[0] == 400
    with monkeypatch.context() as broken:
        broken.setattr(replay, "rank", lambda *_: [])
        assert request("ready=1")[0] == 503
        assert request("step=5")[0] == 503
    assert request("step=5")[0] == 200
    monkeypatch.setattr(replay, "admitted", lambda: False)
    assert request("step=8")[0] == 429
    assert replay.payload.cache_info().currsize == 2


@pytest.mark.parametrize(
    "key,lead,deltas",
    [
        ("A", "checkout", [84.6, 86.47]),
        ("B", "inventory", [-0.24, 0.13]),
        ("C", None, []),
        ("D", None, [0.11, 0.07]),
    ],
)
def test_recorded_comparison_uses_only_published_cut(key, lead, deltas):
    status, data = request("record=" + key)
    assert status == 200
    assert data["profile"] == "recorded-aggregates" and data["case"] == key
    assert data["lead"] == lead
    assert [r["delta"] for r in data["sessions"]] == deltas
    assert data["evidence"]["E1"].startswith("Gateway")
    for item in data["answers"]:
        assert item["refs"] and set(item["refs"]) <= data["evidence"].keys()
    if key == "C":
        assert data["status"] == "Withheld" and "80/96" in data["evidence"]["E2"]
        assert "96/96" not in json.dumps(data)
    if key == "B":
        assert "16/16" in data["evidence"]["E3"]
    assert request("record=" + key)[1] == data


@pytest.mark.parametrize(
    "query",
    [
        "record=E",
        "record=A&record=A",
        "record=A&step=2",
        "record=../A",
        "record=A&tenant=T",
        "record=",
    ],
)
def test_recorded_comparison_closed_query(query):
    assert request(query)[0] == 400


def test_recorded_access_and_load_shedding(monkeypatch):
    from research.experiments.p5.ui.api import replay

    assert request("record=A", HTTP_SEC_FETCH_SITE="cross-site")[0] == 403
    assert request("record=A", method="POST")[0] == 405
    monkeypatch.setattr(replay, "capacity", replay.BoundedSemaphore(0))
    assert request("record=A")[0] == 503
    monkeypatch.setattr(replay, "admitted", lambda: False)
    assert request("record=A")[0] == 429


@pytest.mark.parametrize("key", list("ABCD"))
def test_recorded_handoff_is_cited_and_read_only(key):
    status, data = request("record=" + key)
    assert status == 200
    assert data["strength"] and "probability" not in data["strength"]
    assert all(r in data["evidence"] for r in data["strength_refs"])
    answer = next(a for a in data["answers"] if "recovery" in a["question"])
    assert "No recovery is authorized" in answer["text"]
    assert data["next"] in answer["text"]
    assert set(answer["refs"]) <= set(data["evidence"])
    if key == "C":
        assert "Incomplete" in data["strength"]
