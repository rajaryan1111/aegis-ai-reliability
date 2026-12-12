"""Independent normalized service streams. Only observed values and graph reach rankers."""

from random import Random

FAMILIES = (
    "single",
    "cascade",
    "distraction",
    "gradual",
    "missing",
    "noisy",
    "delayed",
    "shift",
    "healthy",
    "spike",
    "ambiguous",
    "multiple",
)
SPLITS = {"dev": (54011, 36), "validation": (65023, 12), "test": (76031, 12)}


def generate(split):
    seed, reps = SPLITS[split]
    stream = Random(seed)
    cases = []
    for system in (0, 1):
        for family in FAMILIES:
            for _ in range(reps):
                rng = Random(stream.getrandbits(128))
                ids = rng.sample(range(6), 6)
                if split == "test":
                    pairs = (
                        [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5)]
                        if not system
                        else [(i, (i + 1) % 6) for i in range(6)] + [(2, 5), (0, 3)]
                    )
                else:
                    pairs = (
                        [(i, i + 1) for i in range(5)]
                        if not system
                        else [(0, i) for i in range(1, 6)]
                    )
                edges = sorted([ids[a], ids[b]] for a, b in pairs)
                root = rng.randrange(6)
                if family == "cascade":
                    root = rng.choice([a for a, b in edges])
                others = [x for x in range(6) if x != root]
                peer = rng.choice(others)
                channel = rng.randrange(3)
                start = rng.randint(4, 7)
                scale = rng.uniform(3.7, 6.1)
                sigma = (
                    1.45
                    if family == "noisy"
                    else (1.25 if family == "shift" and split == "test" else 0.8)
                )
                sign = rng.choice([-1, 1])
                values = []
                for t in range(12):
                    row = [[rng.gauss(0, sigma) for _ in range(3)] for _ in range(6)]
                    if family == "shift":
                        for v in row:
                            v[(channel + 1) % 3] += 1.6 if split == "test" else 0.7
                    if t >= start and family not in ("healthy", "spike"):
                        ramp = min(1, (t - start + 1) / 5) if family == "gradual" else 1
                        row[root][channel] += sign * scale * ramp
                        if family == "cascade" and t >= start + 2:
                            for a, b in edges:
                                if a == root:
                                    row[b][channel] += sign * scale * 1.32
                        if family == "multiple":
                            row[peer][(channel + 1) % 3] += scale
                        if family == "ambiguous":
                            row[peer] = row[root].copy()
                    if family in ("distraction", "spike") and t == 10:
                        row[peer][channel] += 12
                    values.append([[round(x, 3) for x in v] for v in row])
                lag = [
                    [rng.randrange(4) if family == "delayed" else 0 for _ in ids]
                    for _ in values
                ]
                if family == "missing":
                    for t, row in enumerate(values):
                        for i in ids:
                            if rng.random() < 0.28:
                                row[i] = [None] * 3
                cases.append(
                    (
                        {"edges": edges, "values": values, "lag": lag},
                        {
                            "system": system,
                            "family": family,
                            "target": root if family in FAMILIES[:8] else None,
                            "start": start,
                        },
                    )
                )
    stream.shuffle(cases)
    views, labels = zip(*cases, strict=True)
    return views, labels
