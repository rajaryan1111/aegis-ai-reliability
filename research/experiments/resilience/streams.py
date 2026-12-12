"""Fresh independent episodes with arrival times and separated targets."""

from random import Random

from research.experiments.hardening.episodes import FAMILIES

POSITIVE = (*FAMILIES[:8], "reordered", "late_cascade")
GROUPS = (*POSITIVE, *FAMILIES[8:])
SPLITS = {"dev": (88117, 60), "validation": (99041, 20), "test": (101119, 40)}


def episode(r, system, family, held):
    ids = r.sample(range(6), 6)
    patterns = (
        [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)],
        [(0, i) for i in range(1, 6)],
        [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (3, 5)],
        [(i, (i + 1) % 6) for i in range(6)] + [(4, 1), (2, 0)],
    )
    edges = sorted([ids[a], ids[b]] for a, b in patterns[system + 2 * held])
    cascade = family in ("cascade", "late_cascade")
    root = r.choice([a for a, b in edges]) if cascade else r.randrange(6)
    peer = r.choice([j for j in ids if j != root])
    k = r.randrange(3)
    start = r.randint(4, 7)
    level = r.choice((-1, 1)) * r.uniform(3.7, 6.1)
    noise = {"shift": 1.35 if held else 1.0, "noisy": 1.45}.get(family, 0.8)
    values, lag = [], []
    for t in range(12):
        row = [[r.gauss(0, noise) for _ in range(3)] for _ in ids]
        if family == "shift":
            for v in row:
                v[(k + 1) % 3] += 1.7 if held else 0.9
        if t >= start and family not in ("healthy", "spike"):
            ramp = min(1, (t - start + 1) / 5) if family == "gradual" else 1
            row[root][k] += level * ramp
            if cascade and t >= start + 2:
                for a, b in edges:
                    if a == root:
                        row[b][k] += level * 1.32
            if family == "multiple":
                row[peer][(k + 1) % 3] += r.uniform(3.8, 6.2)
            if family == "ambiguous":
                row[peer] = row[root].copy()
        if family in ("distraction", "spike") and t == 10:
            row[peer][k] += 12
        rounded = [[round(x, 3) for x in v] for v in row]
        if family == "missing":
            for j in ids:
                if r.random() < 0.28:
                    rounded[j] = [None] * 3
        values.append(rounded)
        delays = [0] * 6
        if family in ("delayed", "late_cascade"):
            delays = [r.randrange(4) for _ in ids]
        elif family == "reordered":
            delays = [r.choice((0, 0, 1, 4, 5)) for _ in ids]
        lag.append(delays)
    return (
        {"edges": edges, "values": values, "lag": lag},
        {
            "target": root if family in POSITIVE else None,
            "family": family,
            "system": system,
            "start": start,
        },
    )


def generate(split):
    seed, count = SPLITS[split]
    stream = Random(seed)
    pairs = [
        episode(Random(stream.getrandbits(128)), s, f, split == "test")
        for s in range(2)
        for f in GROUPS
        for _ in range(count)
    ]
    stream.shuffle(pairs)
    return zip(*pairs, strict=True)
