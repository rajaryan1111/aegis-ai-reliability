"""The protected viewer has a fixed synthetic scope and no effect surface."""

import json

import pytest

from research.experiments.p5.ui.api.replay import app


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
