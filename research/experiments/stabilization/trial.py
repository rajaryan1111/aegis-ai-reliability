"""One private shifted-stream comparison using existing PR 12 controls."""

import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

from research.experiments.hardening.archive import digest
from research.experiments.hardening.study import (
    guard,
    hit,
    metrics,
    peak_bytes,
    read,
    write,
)
from research.experiments.resilience.streams import GROUPS, episode
from research.experiments.resilience.trial import METHODS, infer, train, vector
from research.experiments.stabilization.offset import adjust

FAMILIES = (*GROUPS, "signed", "shared")
SPLITS = {"dev": (180011, 60), "validation": (180043, 20), "test": (180077, 20)}
SHIFT = ("shift", "signed")


def sample(rng, system, family, held):
    kind = {"signed": "single", "shared": "healthy"}.get(family, family)
    view, label = episode(rng, system, kind, held)
    label["family"] = family
    if family == "signed":
        # Cover the affected channel without consulting the target.
        offsets = [
            rng.choice((-1, 1))
            * (rng.uniform(1.3, 2.1) if held else rng.uniform(0.8, 1.4))
            for _ in range(3)
        ]
        for row in view["values"]:
            for v in row:
                for k, offset in enumerate(offsets):
                    v[k] = round(v[k] + offset, 3)
    if family == "shared":
        for row in view["values"][label["start"] :]:
            for v in row:
                v[0] += 4.5
    return view, label


def prepare(root, started):
    pins = {}
    seen = set()
    for split, (seed, reps) in SPLITS.items():
        stream = random.Random(seed)
        pairs = [
            sample(random.Random(stream.getrandbits(128)), s, f, split == "test")
            for s in range(2)
            for f in FAMILIES
            for _ in range(reps)
        ]
        stream.shuffle(pairs)
        views, labels = zip(*pairs, strict=True)
        for v in views:
            key = hashlib.sha256(json.dumps(v, sort_keys=True).encode()).digest()
            if key in seen:
                raise ValueError("duplicate episode")
            seen.add(key)
        for path, data in ((split, views), (split + ".truth", labels)):
            write(root / path, data)
            pins[path] = digest(root / path)
        guard(root, started)
    write(root / "sealed", pins)
    return digest(root / "sealed")


def summarize(rows, truth):
    pairs = list(zip(rows, truth, strict=True))
    arms = {}
    for arm in (*METHODS, "adjusted"):
        m = metrics([p[arm] for p in rows], truth)
        m["hits"] = {
            f: sum(
                hit(p[arm], y) if y["target"] is not None else int(p[arm]["released"])
                for p, y in pairs
                if y["family"] == f
            )
            for f in FAMILIES
        }
        if arm != "reference":
            for f in SHIFT:
                errors = [0.0] * 10
                n = 0
                for p, y in pairs:
                    if y["family"] == f:
                        q = p[arm]["confidence"]
                        errors[min(9, int(10 * q))] += q - int(
                            p[arm]["ranking"][0] == y["target"]
                        )
                        n += 1
                m[f + "_ece"] = sum(map(abs, errors)) / n
        arms[arm] = m
    groups = [
        [
            hit(p["adjusted"], y) - hit(p["arrival"], y)
            for p, y in pairs
            if y["system"] == s and y["family"] == f
        ]
        for s in (0, 1)
        for f in SHIFT
    ]
    rng = random.Random(781)
    n = sum(map(len, groups))
    boot = sorted(
        sum(sum(rng.choices(g, k=len(g))) for g in groups) / n for _ in range(10000)
    )
    delta = sum(map(sum, groups)) / n
    a = arms["adjusted"]
    gates = {
        "gain": delta >= 0.1 and boot[249] > 0,
        "calibration": all(a[f + "_ece"] <= 0.10 for f in SHIFT),
        "pooled": a["correct"] >= max(arms[k]["correct"] for k in METHODS),
        "cascade": all(
            a["hits"][f] >= arms["arrival"]["hits"][f]
            for f in ("cascade", "late_cascade")
        ),
        "risk": a["risk"] is not None and a["risk"] <= 0.05,
        "controls": a["false"] == 0,
    }
    return {"arms": arms, "delta": delta, "ci": [boot[249], boot[9749]], "gates": gates}


def run(root):
    if root.is_relative_to(Path.cwd()) or sys.version_info[:2] != (3, 12):
        raise ValueError("new private path outside repository and Python 3.12 required")
    root.mkdir(mode=0o700)
    start = time.monotonic()
    guard(root, start)
    seal = prepare(root, start)

    def load(name):
        return read(root / name, read(root / "sealed", seal)[name])

    def fit(transform):
        return train(
            [vector(transform(v)) for v in load("dev")],
            load("dev.truth"),
            [vector(transform(v)) for v in load("validation")],
            load("validation.truth"),
        )

    write(root / "models", [fit(lambda v: v), fit(adjust)])
    pin = digest(root / "models")
    base, new = read(root / "models", pin)
    guard(root, start)
    rows = [
        {**infer(v, base), "adjusted": infer(adjust(v), new)["arrival"]}
        for v in load("test")
    ]
    write(root / "predictions", rows)
    receipt = {
        "sealed": seal,
        "models": pin,
        "predictions": digest(root / "predictions"),
    }
    write(root / "receipt", receipt)
    write(
        root / "score",
        summarize(
            read(root / "predictions", receipt["predictions"]), load("test.truth")
        ),
    )
    guard(root, start)
    write(
        root / "resources",
        {
            "seconds": time.monotonic() - start,
            "peak": peak_bytes(),
            "python": sys.version,
        },
    )
    print(digest(root / "receipt"), digest(root / "score"))


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
