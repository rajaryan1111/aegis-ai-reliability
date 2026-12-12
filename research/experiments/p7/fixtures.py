"""Generate disjoint owned incident families; split model views from test truth."""

from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path

import numpy as np

from aegis.detection import CHANNELS, causal_windows
from aegis.study import Scenario, observations


def graph_view(rng, extra):
    order = rng.permutation(6)
    adj = np.zeros((6, 6), dtype=np.float32)
    for i, src in enumerate(order):
        adj[src, order[(i + 1) % 6]] = 1
    if extra:
        adj[order[0], order[3]] = adj[order[2], order[4]] = 1
    while True:
        perm = rng.permutation(6)
        shuffled = adj[np.ix_(perm, perm)]
        if not np.array_equal(adj, shuffled):
            return adj, shuffled


def generate(study, dest: Path):
    rng = np.random.default_rng(71031 if study == "temporal" else 72041)
    views, gold = {}, {}
    for system in range(2):
        families = list(product(range(6), range(3)))
        rng.shuffle(families)
        for i, (target, channel) in enumerate(families):
            split = "train" if i < 11 else "val" if i < 14 else "test"
            if study == "topology" and system == 1:
                split = "transfer"
            case_id = f"{system}-{i:02}"
            prefix = split + "_" + case_id
            start = datetime(2026, 12, 10, tzinfo=UTC) + timedelta(minutes=20 * i)
            case = Scenario(
                ("alpha", "new")[system],
                target,
                channel,
                start,
                split,
                int(rng.integers(2**62)),
            )
            rows = observations(case)
            adj, shuffled = graph_view(rng, system == 1)
            if study == "topology":
                for row in rows:
                    tick = (row["event_time"] - start).total_seconds() / 15
                    node = int(row["service"].split("-")[1])
                    if (
                        22 <= tick < 24
                        and adj[target, node]
                        and row["metric"] == CHANNELS[channel]
                    ):
                        row["value"] += 0.75 * (45, 0.12, 45)[channel]
            windows = causal_windows(rows, start, start + timedelta(minutes=8))
            x = np.asarray(
                [[w.values[f"svc-{j}"] for j in range(6)] for w in windows],
                dtype=np.float32,
            )
            if x.shape != (29, 6, 3) or not np.isfinite(x).all():
                raise ValueError("unregistered or incomplete window")
            perm = rng.permutation(6)
            target = int(np.flatnonzero(perm == target)[0])
            views[prefix + "_x"] = (
                x[:, perm]
                if study == "temporal" or split == "train"
                else x[[0, 20]][:, perm]
            )
            if study == "topology":
                views[prefix + "_g"] = adj[np.ix_(perm, perm)]
                views[prefix + "_s"] = shuffled[np.ix_(perm, perm)]
            labels = views if split in ("train", "val") else gold
            labels[prefix + "_y"] = np.int64(target)
    for filename, data in (("inputs", views), ("gold", gold)):
        with (dest / (study + "-" + filename + ".npz")).open("xb") as f:
            np.savez_compressed(f, **data)


def batch(data, split, field):
    keys = sorted(
        k for k in data if k.startswith(split + "_") and k.endswith("_" + field)
    )
    if not keys:
        raise ValueError("empty split")
    return np.stack([data[k] for k in keys])
