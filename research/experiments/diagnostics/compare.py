"""Frozen descriptive comparators. No controller inputs or serving path."""

from datetime import UTC, datetime
from statistics import mean

from aegis.detection import Window, rank
from aegis.live.ledger import SERVICES
from aegis.live.measures import LIMIT, MS, groups, latency, linked, rate, self_time


def interval(k, n):
    if not n:
        return None
    z = 1.96
    p = k / n
    m = p + z * z / (2 * n)
    d = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return [max(0, (m - d) / (1 + z * z / n)), min(1, (m + d) / (1 + z * z / n))]


def calibration(pairs):
    bins = [[], [], [], []]
    for prob, hit in pairs:
        bins[sum(prob >= b for b in (0.5, 0.75, 1))].append(prob - int(hit))
    return {
        "bins": list(map(len, bins)),
        "ece": sum(abs(sum(group)) for group in bins) / len(pairs),
        "brier": mean((p - int(h)) ** 2 for p, h in pairs),
    }


def rank_local(before, now):
    def local(rows, i):
        s = SERVICES[i]
        if not rows[s]:
            raise ValueError("missing service")
        if i == len(SERVICES) - 1:
            return latency(rows[s]), rate(rows[s])
        child = SERVICES[i + 1]
        if not rows[child] or {o.trace for o in rows[s]} != {
            o.trace for o in rows[child]
        }:
            raise ValueError("missing child")
        return self_time(rows, s, child), rate(rows[s]) - rate(rows[child])

    scores = {}
    for i, s in enumerate(SERVICES):
        old, errors = local(before, i)
        new, current = local(now, i)
        scores[s] = max((new - old) / 15, (current - errors) / 0.1)
    return sorted(SERVICES, key=lambda s: -scores[s])


def assess(cut):
    before, now = groups(cut)
    if not linked(before) or not linked(now):
        return {}

    def values(rows):
        return {s: (latency(rows[s]), rate(rows[s]), len(rows[s])) for s in SERVICES}

    w = Window(
        datetime.fromtimestamp(cut.cutoff / 1e9, UTC),
        values(now),
        {s: (16,) * 3 for s in SERVICES},
    )
    p2 = [
        c.service for c in rank(w, values(before), {s: (15, 0.1, 10) for s in SERVICES})
    ]

    def first(s):
        threshold = latency(before[s]) + LIMIT
        return min(
            (o.event_ns for o in now[s] if o.error or o.duration_ns / MS >= threshold),
            default=cut.cutoff,
        )

    local = rank_local(before, now)
    roots = sorted(now["gateway"], key=lambda o: o.event_ns)
    votes = 0
    for i in range(0, 16, 4):
        ids = {o.trace for o in roots[i : i + 4]}
        block = {s: [o for o in now[s] if o.trace in ids] for s in SERVICES}
        votes += rank_local(before, block)[0] == local[0]

    def own(s, i, rows):
        return self_time(rows, s, SERVICES[i + 1]) if i < 2 else latency(rows[s])

    deltas = [own(s, i, now) - own(s, i, before) for i, s in enumerate(SERVICES)]
    return {
        "p2": p2,
        "temporal": sorted(SERVICES, key=first),
        "exclusive": local,
        "vote": votes / 4,
        "offset": any(latency(before[s]) >= 25 for s in SERVICES),
        "broad": all(2 <= x < 25 for x in deltas),
    }
