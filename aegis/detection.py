"""Pure, label-free P2 decision windows over normalized observations."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean

CHANNELS = ("latency", "error_rate", "requests")
STRIDE = timedelta(seconds=15)
LOOKBACK = timedelta(seconds=60)


@dataclass(frozen=True)
class Window:
    cutoff: datetime
    values: dict[str, tuple[float | None, ...]]
    counts: dict[str, tuple[int, ...]]


@dataclass(frozen=True)
class Candidate:
    service: str
    score: float
    channel: str


@dataclass(frozen=True)
class Alert:
    service: str
    start: datetime


def causal_windows(rows: list[dict], start: datetime, end: datetime) -> list[Window]:
    """Project onto [cut−60 s, cut), with arrival ≤ cut. Unknown arrival is excluded."""
    return _windows(rows, start, end, event_time_only=False)


def archival_windows(rows: list[dict], start: datetime, end: datetime) -> list[Window]:
    """Project an archive on event time alone. All arrival clocks must be absent."""
    return _windows(rows, start, end, event_time_only=True)


def _windows(
    rows: list[dict], start: datetime, end: datetime, *, event_time_only: bool
) -> list[Window]:
    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError("invalid_window")
    buckets = defaultdict(list)
    services = set()
    for row in rows:
        service = row["service"]
        services.add(service)
        event = row["event_time"]
        arrived = row["arrived_at"]
        if event_time_only and arrived is not None:
            raise ValueError("recorded_arrival_in_archive")
        available = event if event_time_only else arrived
        if available is None or row["value"] is None or not start <= event < end:
            continue
        if available < event:
            raise ValueError("invalid_arrival")
        first = max(4, (event - start) // STRIDE + 1)
        cut = start + first * STRIDE
        while cut <= end and cut <= event + LOOKBACK:
            if available <= cut:
                buckets[cut, service, row["metric"]].append(row["value"])
            cut += STRIDE
    windows = []
    cut = start + LOOKBACK
    while cut <= end:
        values = {}
        counts = {}
        for service in sorted(services):
            columns = [buckets[cut, service, name] for name in CHANNELS]
            values[service] = tuple(fmean(c) if c else None for c in columns)
            counts[service] = tuple(map(len, columns))
        windows.append(Window(cut, values, counts))
        cut += STRIDE
    return windows


def detect(windows: list[Window], *, latency_limit: float) -> list[Alert]:
    """One event per contiguous run of service latency breaches."""
    last: dict[str, datetime] = {}
    alerts = []
    for window in windows:
        for service, values in window.values.items():
            if values[0] is not None and values[0] > latency_limit:
                if last.get(service) != window.cutoff - STRIDE:
                    alerts.append(Alert(service, window.cutoff))
                last[service] = window.cutoff
    return alerts


def rank(window: Window, centers: dict, scales: dict) -> list[Candidate]:
    """Return a stable full ranking. Explicitly mark candidates with no common signal."""
    candidates = []
    for service, values in window.values.items():
        scores = []
        for value, center, scale, name in zip(
            values, centers[service], scales[service], CHANNELS, strict=True
        ):
            if value is not None and center is not None:
                if scale <= 0:
                    raise ValueError("invalid_scale")
                scores.append((abs(value - center) / scale, name))
        score, channel = max(scores, default=(0.0, "unobserved"))
        candidates.append(Candidate(service, score, channel))
    return sorted(
        candidates,
        key=lambda item: (item.channel == "unobserved", -item.score, item.service),
    )
