"""Unit contracts for the owned monitoring boundary, without requiring a vendor binary."""

from research.experiments.stack import sustain


def test_historical_up_cannot_release_a_new_scrape(monkeypatch):
    class Probe(sustain.Monitor):
        def __init__(self):
            self.calls = 0

        def read(self, query, timeout="1s"):
            self.calls += 1
            if "timestamp" not in query:
                return {"data": {"result": [{"value": [105, "1"]}]}}
            assert 'up{job="shop"}' in query and "== 1" in query
            return {
                "data": {
                    "result": [{"value": [105, "99" if self.calls == 1 else "101"]}]
                }
            }

    monkeypatch.setattr(sustain.time, "time", iter([100.0, 102.0]).__next__)
    monkeypatch.setattr(sustain.time, "sleep", lambda _: None)
    probe = Probe()
    sustain.wait_up(probe)
    assert probe.calls == 2


def test_dashboard_scopes_service_and_disables_anonymous_access(tmp_path):
    import json

    import pytest

    from research.experiments.stack.dashboard import provision, settings

    with pytest.raises(ValueError):
        provision(tmp_path, 70000)
    provision(tmp_path, 19090)
    view = json.loads((tmp_path / "views/checkout.json").read_text())
    assert view["timezone"] == "utc" and view["editable"] is False
    assert (
        view["templating"]["list"][0]["query"]
        == "shop.gateway,shop.checkout,shop.inventory"
    )
    assert all(
        '{service="$service"}' in p["targets"][0]["expr"] for p in view["panels"]
    )
    assert (
        "http://127.0.0.1:19090"
        in (tmp_path / "provisioning/datasources/shop.yaml").read_text()
    )
    assert "[auth.anonymous]\nenabled = false" in settings(13000, "unused", "unused")


def test_refuse_wrong_binary_and_monitor_sample_errors(tmp_path):
    import pytest

    from research.experiments.stack.demo import PROM, check

    path = tmp_path / "wrong-build"
    with pytest.raises(ValueError, match="Missing executable"):
        check(path, PROM)
    path.write_text("unexpected content")
    path.chmod(0o700)
    with pytest.raises(ValueError, match="does not match"):
        check(path, PROM)
    with pytest.raises(ValueError, match="unrecognized"):
        sustain.metric(r"used =(\d+)", "unsupported")
