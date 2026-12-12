"""Single-run sealed comparison. Use the independent reader for replication."""

import hashlib
import json
import os
import platform
import random
import sys
import time
from pathlib import Path

from research.experiments.hardening.archive import digest
from research.experiments.hardening.ranking import ARMS, features, order, predict
from research.experiments.hardening.study import (
    fit,
    guard,
    hit,
    metrics,
    peak_bytes,
    read,
    write,
)
from research.experiments.resilience.arrival import assess
from research.experiments.resilience.streams import GROUPS, POSITIVE, SPLITS, generate

METHODS = (*ARMS, "arrival")


def vector(view):
    scores: dict = features(view)[1]
    scores["arrival"], scores["conflict"] = assess(view)
    return scores


def bucket(row):
    ranking, strength, margin, b = order(row["arrival"])
    return ranking, strength, margin, 12 if row["conflict"] else b


def release(row, cal, threshold):
    ranking, strength, margin, b = bucket(row)
    return {
        "confidence": cal[b],
        "ranking": ranking,
        "released": not row["conflict"]
        and strength >= 3
        and margin > 0
        and cal[b] >= threshold,
    }


def train(dev, truth, validation, labels):
    model = fit(dev, truth, validation, labels)
    model["comparator"] = max(
        ("hybrid", "temporal", "reference", "calibrated"),
        key=lambda a: model[a]["validation_hits"],
    )
    counts = [[1, 2] for _ in range(13)]
    for row, y in zip(dev, truth, strict=True):
        rank, _, _, b = bucket(row)
        counts[b][0] += int(rank[0] == y["target"])
        counts[b][1] += 1
    cal = [k / n for k, n in counts]
    best = (-1, -1, 1.1)
    for threshold in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
        m = metrics([release(row, cal, threshold) for row in validation], labels)
        if m["released"] and m["risk"] <= 0.10 and m["control_rate"] <= 0.05:
            best = max(best, (m["correct"], -m["wrong"], threshold))
    model["arrival"] = {
        "calibration": cal,
        "threshold": best[-1],
        "validation_hits": best[0],
    }
    return model


def infer(view, model):
    row = vector(view)
    output = {
        a: predict(a, row[a], model[a]["calibration"], model[a]["threshold"])
        for a in ARMS
    }
    cfg = model["arrival"]
    output["arrival"] = release(row, cfg["calibration"], cfg["threshold"])
    return output


def report(rows, labels, base):
    arms = {}
    paired = list(zip(rows, labels, strict=True))
    for arm in METHODS:
        m = metrics([p[arm] for p in rows], labels)
        m["families"] = {
            f: sum(
                hit(p[arm], y) if f in POSITIVE else int(p[arm]["released"])
                for p, y in paired
                if y["family"] == f
            )
            for f in GROUPS
        }
        shift = [(p[arm], y) for p, y in paired if y["family"] == "shift"]
        m["shift_ece"] = None
        if arm != "reference":
            residuals = [0.0] * 10
            for p, y in shift:
                q = p["confidence"]
                residuals[min(int(10 * q), 9)] += q - int(
                    p["ranking"][0] == y["target"]
                )
            m["shift_ece"] = sum(map(abs, residuals)) / len(shift)
        arms[arm] = m
    groups = [
        [
            hit(p["arrival"], y) - hit(p[base], y)
            for p, y in paired
            if y["system"] == system and y["family"] == f
        ]
        for f in POSITIVE
        if "cascade" not in f
        for system in (0, 1)
    ]
    rng = random.Random(618)
    n = sum(map(len, groups))
    boot = sorted(
        sum(sum(rng.choices(g, k=len(g))) for g in groups) / n for _ in range(10000)
    )
    return {
        "arms": arms,
        "comparator": base,
        "delta": sum(map(sum, groups)) / n,
        "ci": [boot[249], boot[9749]],
    }


def prepare(root, start):
    pins = {}
    seen = set()
    for name in SPLITS:
        views, labels = generate(name)
        for view in views:
            key = hashlib.sha256(json.dumps(view, sort_keys=True).encode()).digest()
            if key in seen:
                raise ValueError("duplicate view")
            seen.add(key)
        for path, data in ((name, views), (name + ".truth", labels)):
            write(root / path, data)
            pins[path] = digest(root / path)
        guard(root, start)
    return pins


def run(root):
    if root.is_relative_to(Path.cwd()) or sys.version_info[:2] != (3, 12):
        raise ValueError(
            "use Python 3.12 and a new private destination outside checkout"
        )
    root.mkdir(mode=0o700)
    start = time.monotonic()
    cpu = time.process_time()
    guard(root, start)
    pins = prepare(root, start)
    write(root / "sealed", pins)
    seal = digest(root / "sealed")

    def load(name):
        return read(root / name, read(root / "sealed", seal)[name])

    model = train(
        [vector(v) for v in load("dev")],
        load("dev.truth"),
        [vector(v) for v in load("validation")],
        load("validation.truth"),
    )
    write(root / "model", model)
    pin = digest(root / "model")
    guard(root, start)
    started = time.perf_counter()
    frozen = read(root / "model", pin)
    outputs = [infer(view, frozen) for view in load("test")]
    elapsed = time.perf_counter() - started
    write(root / "predictions", outputs)
    receipt = {
        "sealed": seal,
        "model": pin,
        "predictions": digest(root / "predictions"),
    }
    write(root / "receipt", receipt)
    result = report(
        read(root / "predictions", receipt["predictions"]),
        load("test.truth"),
        model["comparator"],
    )
    write(root / "score", result)
    guard(root, start)
    write(
        root / "resources",
        {
            "cpu": time.process_time() - cpu,
            "wall": time.monotonic() - start,
            "peak": peak_bytes(),
            "test_seconds": elapsed,
            "python": sys.version,
            "os": platform.system(),
        },
    )
    print("receipt", digest(root / "receipt"), "score", digest(root / "score"))


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
