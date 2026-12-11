import http.client
import json
import threading
from uuid import uuid4

import pytest

from research.experiments.p4 import health_probe as probe
from research.experiments.p4 import health_service as service
from research.experiments.p4 import target_store

SECOND = 10**9


class Clock:
    def __init__(self):
        self.now = 10 * SECOND

    def read(self):
        return self.now

    def sleep(self, seconds):
        self.now += round(seconds * SECOND)


def test_guest_health_states_and_guard():
    for persistent in (False, True):
        assert service.status("/checkout", 299.99, 1, True, persistent) == 200
        assert service.status("/checkout", 300, 1, True, persistent) == 503
        assert service.status("/checkout", 330, 2, False, persistent) == (
            503 if persistent else 200
        )
        assert service.status("/checkout", 0, 2, False, persistent) == (
            503 if persistent else 200
        )
        assert service.status("/guard", 365, 1, True, persistent) == 200
        assert service.status("/checkout", 360, 3, True, persistent) == 503


def test_readonly_http_with_disposable_target(tmp_path, monkeypatch):
    monkeypatch.setattr(target_store, "DATABASE", tmp_path / "fixture.db")
    tenant, target, incident = uuid4(), uuid4(), uuid4()
    target_store.provision(tenant, target, incident)
    with service.server(port=0) as workload:
        thread = threading.Thread(target=workload.serve_forever, daemon=True)
        thread.start()
        try:
            port = workload.server_port
            for path in ("/checkout", "/guard"):
                sample = probe.fetch(path, port)
                assert sample["status"] == 200
                assert sample["target"] == str(target)
                assert sample["generation"] == 1
                assert sample["sent_ns"] <= sample["source_ns"] <= sample["received_ns"]
                assert sample["latency_ns"] > 0

            client = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
            client.request("POST", "/checkout")
            assert client.getresponse().status == 501
            client.close()
        finally:
            workload.shutdown()
            thread.join(timeout=2)
    assert target_store.observe()["generation"] == 1


def capture(clock, *, glitch=None, wall=None):
    if wall is None:
        wall = clock.read
    scope = {key: str(uuid4()) for key in ("target", "tenant", "incident", "boot")}

    def read(path):
        second = int(clock.now / SECOND)
        sent = wall()
        clock.sleep(0.025 if path == "/checkout" else 0.005)
        row = dict(
            scope,
            path=path,
            status=503 if path == "/guard" and second == 13 else 200,
            generation=1,
            sent_ns=sent,
            received_ns=wall(),
            source_ns=wall(),
            latency_ns=wall() - sent,
        )
        if glitch and second == 12 and path == "/checkout":
            glitch(row)
        return row

    return probe.windows(
        2, read=read, monotonic=clock.read, wall=wall, sleep=clock.sleep
    )


def test_measured_windows_contiguous_and_reproducible():
    clock = Clock()
    first, second = capture(clock)
    assert first["requests"] == second["requests"] == 60
    assert first["errors"] == 0 and first["guard"] == 1 and second["guard"] == 0
    assert first["p95_ms"] == second["p95_ms"] == 25
    assert first["end_ns"] == second["start_ns"]
    assert len(json.loads(json.dumps(first))["samples"]) == 60


@pytest.mark.parametrize(
    "glitch",
    [
        lambda r: r.update(source_ns=r["sent_ns"] - 1),
        lambda r: r.update(generation=2),
        lambda r: r.update(boot=str(uuid4())),
        lambda r: r.update(latency_ns=0),
    ],
)
def test_missing_or_mixed_evidence_is_rejected(glitch):
    with pytest.raises(ValueError):
        list(capture(Clock(), glitch=glitch))


def test_observer_stall_cannot_backfill_window():
    clock = Clock()
    stream = capture(clock)
    next(stream)
    clock.sleep(2)
    with pytest.raises(ValueError, match="cadence"):
        next(stream)


@pytest.mark.parametrize("step_ms", [3, 110])
def test_observer_waits_for_utc_slot_and_rejects_large_clock_step(step_ms):
    clock = Clock()
    step_at = clock.now + 5 * SECOND

    def wall():
        return clock.now - (step_ms * 1_000_000 if clock.now >= step_at else 0)

    stream = capture(clock, wall=wall)
    if step_ms > 100:
        with pytest.raises(ValueError, match="cadence or clock discontinuity"):
            next(stream)
    else:
        first = next(stream)
        for i, pair in enumerate(first["samples"]):
            assert pair["checkout"]["sent_ns"] >= first["start_ns"] + i * SECOND
