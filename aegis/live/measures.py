"""Matched request measurements for a fixed 16-request comparison window."""

import itertools
from collections import defaultdict
from datetime import UTC, datetime
from statistics import median

from aegis.detection import Window, rank
from aegis.live.ledger import SERVICES, Observation, Snapshot

MS = 1_000_000
COUNT = 16
LIMIT = 25


def utc(ns: int) -> str:
    return datetime.fromtimestamp(ns / 1e9, UTC).isoformat(timespec="milliseconds")


def latency(rows: list[Observation]) -> float:
    return median(o.duration_ns for o in rows) / MS if rows else 0.0


def rate(rows: list[Observation]) -> float:
    return sum(o.error for o in rows) / len(rows) if rows else 0.0


def breach(now: list[Observation], before: list[Observation]) -> bool:
    return bool(
        now
        and before
        and (
            latency(now) - latency(before) >= LIMIT or rate(now) - rate(before) >= 0.25
        )
    )


def groups(cut: Snapshot):
    before: dict[str, list[Observation]] = {s: [] for s in SERVICES}
    now: dict[str, list[Observation]] = {s: [] for s in SERVICES}
    for entry in cut.rows:
        row = entry.observation
        if row.event_ns < cut.cutoff and entry.arrived_ns <= cut.cutoff:
            (before if row.event_ns < cut.boundary else now)[row.service].append(row)
    return before, now


def chart(cut: Snapshot) -> str:
    """P2 service ranking, using matched medians instead of synthetic time strides."""
    before, now = groups(cut)

    def values(rows):
        return {
            s: (latency(r) if r else None, rate(r) if r else None, len(r))
            for s, r in rows.items()
        }

    window = Window(
        datetime.fromtimestamp(cut.cutoff / 1e9, UTC),
        values(now),
        {s: (len(r),) * 3 for s, r in now.items()},
    )
    return rank(window, values(before), {s: (15.0, 0.1, 10.0) for s in SERVICES})[
        0
    ].service


def linked(rows: dict[str, list[Observation]]) -> bool:
    """One nested gateway → checkout → inventory chain per root, no orphan substitutions."""
    traces: dict[str, dict[str, Observation]] = defaultdict(dict)
    for service, samples in rows.items():
        if len(samples) != COUNT:
            return False
        for sample in samples:
            if service in traces[sample.trace]:
                return False
            traces[sample.trace][service] = sample
    if len(traces) != COUNT:
        return False
    for trace in traces.values():
        for parent, child in itertools.pairwise(SERVICES):
            p, c = trace[parent], trace[child]
            if (
                p.span != c.parent
                or p.event_ns > c.event_ns
                or p.event_ns + p.duration_ns < c.event_ns + c.duration_ns
            ):
                return False
    return True


def self_time(rows: dict[str, list[Observation]], service: str, child: str) -> float:
    durations = {o.trace: o.duration_ns for o in rows[child]}
    return median((o.duration_ns - durations[o.trace]) / MS for o in rows[service])


def first_crossing(before, now, affected: list[str]) -> int | None:
    return min(
        (
            o.event_ns
            for s in affected
            for o in now[s]
            if (
                o.duration_ns / MS >= latency(before[s]) + LIMIT
                or (o.error and rate(now[s]) - rate(before[s]) >= 0.25)
            )
        ),
        default=None,
    )
