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
