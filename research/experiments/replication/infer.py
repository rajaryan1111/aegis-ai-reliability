"""Frozen label-free shadow ranking. No controller import or history lookup."""

import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from aegis.detection import Window, rank


def covered(intervals):
    total = 0
    end = None
    for start, stop in sorted(intervals):
        if end is None or start >= end:
            total += stop - start
        else:
            total += max(0, stop - end)
        end = stop if end is None else max(end, stop)
    return total


def decide(data, *, local_times=None):
    if set(data) != {"rows", "switch", "cutoff"} or len(data["rows"]) > 128:
        raise ValueError("scope")
    switch, cutoff = data["switch"], data["cutoff"]
    traces = defaultdict(dict)
    for i, name, span, parent, start, end, revision in data["rows"]:
        if not (0 <= i < 16 and 0 <= start < end <= cutoff and span not in traces[i]):
            raise ValueError("clock or span")
        traces[i][span] = (name, parent, start, end, revision)
    # Derive the expected multiset of observed direct edges from baseline only.
    edges = {}
    revised = set()
    duration = defaultdict(lambda: defaultdict(float))
    exclusive = defaultdict(lambda: defaultdict(float))
    naive = defaultdict(lambda: defaultdict(float))
    valid = set()
    starts = defaultdict(dict)
    for i, nodes in sorted(traces.items()):
        children = defaultdict(list)
        shape = Counter()
        ok = True
        roots = 0
        for name, parent, start, end, rev in nodes.values():
            if name == "checkout" and rev == "v2":
                revised.add(i)
            if parent == -1:
                roots += 1
                ok &= (start >= switch) == (i >= 8)
                shape[("", name)] += 1
            elif parent in nodes:
                outer = nodes[parent]
                shape[outer[0], name] += 1
                children[parent].append((start, end))
                ok &= outer[2] <= start < end <= outer[3]
            else:
                ok = False
        edges[i] = shape
        if ok and roots == 1:
            valid.add(i)
        for sid, (s, _, start, end, _) in nodes.items():
            duration[s][i] += end - start
            starts[s][i] = min(start, starts[s].get(i, start))
            spans = children[sid]
            naive[s][i] += end - start - sum(b - a for a, b in spans)
            exclusive[s][i] += end - start - covered(spans)
    if not duration or not set(range(8)).issubset(valid):
        raise ValueError("unusable reference")
    complete = (
        len(valid) == 16
        and len(revised) == 4
        and min(revised) >= 8
        and all(shape == edges[0] for shape in edges.values())
    )
    services = sorted(duration)

    def med(series, period):
        values = [v for i, v in series.items() if (i >= 8) == period]
        return median(values) if values else None

    def values(post):
        return {
            s: (med(duration[s], post), 0.0, sum((i >= 8) == post for i in duration[s]))
            for s in services
        }

    baseline, now = values(False), values(True)
    w = Window(
        datetime.fromtimestamp(0, UTC),
        now,
        {s: (int(now[s][2]),) * 3 for s in services},
    )
    p2 = [c.service for c in rank(w, baseline, {s: (15, 0.1, 10) for s in services})]

    def strength(series, exposure):
        ref = med(series, False)
        current = med(series, True)
        if current is None or ref is None:
            return -1e6
        return max(current - ref, contrast(series)) if exposure else current - ref

    def contrast(series):
        old = [v for i, v in series.items() if i >= 8 and i not in revised]
        new = [v for i, v in series.items() if i in revised]
        return median(new) - median(old) if old and new else 0

    def crossing(s):
        ref = baseline[s][0]
        if ref is None:
            return cutoff
        return min(
            (starts[s][i] for i, v in duration[s].items() if i >= 8 and v - ref >= 25),
            default=cutoff,
        )

    if local_times is not None:
        local_times.update(exclusive)
    detected = any(strength(duration[s], True) >= 25 for s in services)
    scores = {s: strength(exclusive[s], True) for s in services}
    order = sorted(services, key=lambda s: -scores[s])
    top = order[0]
    active = [s for s in order if scores[s] >= 25]
    offset = any(b[0] is not None and b[0] >= 25 for b in baseline.values())
    lead = None
    if not complete or len(active) > 1 or (detected and not active):
        outcome = "hold"
    elif not detected:
        outcome = "quiet"
    else:
        lead = top
        outcome = (
            "release"
            if lead == "checkout" and contrast(exclusive[top]) >= 25
            else "service"
        )
    margin = scores[top] - (scores[order[1]] if len(order) > 1 else 0)
    tier = ("strong" if not offset and margin >= 15 else "limited") if lead else outcome
    return {
        "outcome": outcome,
        "lead": lead,
        "tier": tier,
        "detected": detected,
        "complete": complete,
        "offset": offset,
        "active": active,
        "p2": p2,
        "temporal": sorted(services, key=crossing),
        "subtraction": sorted(services, key=lambda s: -strength(naive[s], False)),
        "union": order,
        "admitted": len(data["rows"]),
    }


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(decide(json.loads(line))), flush=True)
