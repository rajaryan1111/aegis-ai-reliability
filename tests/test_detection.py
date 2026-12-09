from datetime import UTC, datetime, timedelta
from uuid import UUID

import pyarrow.parquet as pq

from aegis.detection import causal_windows, detect, rank
from aegis.ingestion import ingest_registered
from aegis.lab import FIXTURE


def test_t03_fixture_decisions_are_causal_and_deduplicated(tmp_path):
    case = ingest_registered(
        (FIXTURE / "manifest.json").read_bytes(),
        (FIXTURE / "telemetry.json").read_bytes(),
        store_root=tmp_path,
        tenant_id=UUID(int=1),
    )
    rows = pq.read_table(tmp_path / case.partition_path).to_pylist()
    start = datetime(2026, 12, 1, tzinfo=UTC)
    windows = causal_windows(rows, start, start + timedelta(seconds=120))
    assert len(windows) == 5
    assert windows[0].values["svc-01"][0] == 94 / 3
    assert windows[0].counts["svc-01"] == (3, 4, 4)
    alerts = detect(windows, latency_limit=70)
    assert len(alerts) == 1
    assert alerts[0].start == start + timedelta(seconds=75)
    assert alerts[0].service == "svc-02"
    assert detect(windows[:1], latency_limit=70) == []
    ranked = rank(
        windows[1], windows[0].values, {"svc-01": (1, 0.01, 1), "svc-02": (1, 0.01, 1)}
    )
    assert ranked[0].service == "svc-02" and ranked[0].channel == "latency"
    assert len(ranked) == 2
    for row in rows:
        if row["event_time"] >= start + timedelta(seconds=60):
            row["value"] = 9999
            row["arrived_at"] = None
    changed = causal_windows(rows, start, start + timedelta(seconds=120))
    assert changed[0] == windows[0]
    assert not detect(changed, latency_limit=70)


def test_late_points_only_affect_eligible_cuts():
    start = datetime(2026, 12, 1, tzinfo=UTC)
    rows = [
        {
            "service": "svc",
            "metric": "latency",
            "value": 10.0,
            "event_time": start + timedelta(seconds=45),
            "arrived_at": start + timedelta(seconds=61),
        }
    ]
    first, second = causal_windows(rows, start, start + timedelta(seconds=75))
    assert first.values["svc"][0] is None
    assert second.values["svc"][0] == 10


def test_archival_windows_never_discard_a_recorded_arrival():
    import pytest

    from aegis.detection import archival_windows

    start = datetime(2026, 12, 1, tzinfo=UTC)
    row = {
        "service": "svc",
        "metric": "latency",
        "value": 100.0,
        "event_time": start,
        "arrived_at": start + timedelta(seconds=90),
    }
    with pytest.raises(ValueError, match="recorded_arrival_in_archive"):
        archival_windows([row], start, start + timedelta(seconds=60))
