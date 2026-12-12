"""Event-time recovery uses only evidence received by the decision cutoff."""

import itertools
from statistics import median


def _channel(view, service, channel, cut):
    # The input array is indexed by event time, independently of arrival order.
    events = [
        (t, view["values"][t][service][channel])
        for t in range(cut + 1)
        if t + view["lag"][t][service] <= cut
        and view["values"][t][service][channel] is not None
    ]
    recent = [(t, x) for t, x in events if t > cut - 6]
    if len(recent) < 2 or recent[-1][0] < cut - 3:
        return 0.0, cut + 1, 0
    center = median(x for _, x in recent[-3:])
    sign = 1 if center >= 0 else -1
    consistent = [t for t, x in events if sign * x >= 2.5]
    support = sum(t > cut - 6 for t in consistent)
    if support < 2 or consistent[-1] < cut - 3:
        return 0.0, cut + 1, 0
    onset = next(
        (a for a, b in itertools.pairwise(consistent) if b - a <= 3),
        cut + 1,
    )
    # Two observations must corroborate the magnitude of a possible spike.
    floor = sorted((sign * x for _, x in recent), reverse=True)[1]
    strength = min(abs(center), floor + 0.5, 7.0) + 0.22 * min(support, 5)
    return strength, onset, sign


def assess(view, cut=11):
    if not 0 <= cut < len(view["values"]):
        raise ValueError("invalid cutoff")
    channels = [
        max((*_channel(view, j, k, cut), k) for k in range(3)) for j in range(6)
    ]
    scores = [row[0] for row in channels]
    active = {j for j, x in enumerate(scores) if x >= 3}
    explained = set()
    for src, dst in view["edges"]:
        if src not in active or dst not in active:
            continue
        a, b = channels[src], channels[dst]
        if a[1] < b[1] <= cut and a[2:] == b[2:]:
            scores[src] += 1.4
            scores[dst] -= 1.4
            explained.add(dst)
    conflict = len(active - explained) > 1
    return scores, conflict
