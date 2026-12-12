"""Serial synthetic localization experiment. Only the evaluator reads sealed test labels."""

import hashlib
import json
import math
import os
import platform
import random
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean, median

from research.experiments.hardening.archive import digest
from research.experiments.hardening.episodes import FAMILIES, SPLITS, generate
from research.experiments.hardening.ranking import ARMS, features, order, predict

ROOT = Path(__file__).resolve().parent
GIB = 1024**3


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, sort_keys=True, allow_nan=False, separators=(",", ":"))


def read(path, pin):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError("input mismatch")
    return json.loads(data)


def peak_bytes():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


def guard(folder, start):
    if (
        time.monotonic() - start > 240
        or peak_bytes() > GIB
        or shutil.disk_usage(folder).free < 10 * GIB
        or sum(p.stat().st_size for p in folder.iterdir()) > 256 * 1024**2
    ):
        raise RuntimeError("budget exhausted")


def fit(dev, truth, validation, labels):
    model = {}
    for arm in ARMS:
        counts = [[1, 2] for _ in range(12)]
        for row, y in zip(dev, truth, strict=True):
            rank, _, _, b = order(row[arm])
            counts[b][0] += int(rank[0] == y["target"])
            counts[b][1] += 1
        cal = [h / n for h, n in counts]
        best = (-1, -1, 1.1)
        for threshold in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
            candidates = [predict(arm, row[arm], cal, threshold) for row in validation]
            m = metrics(candidates, labels)
            if arm == "reference" or (
                m["released"] and m["risk"] <= 0.10 and m["control_rate"] <= 0.05
            ):
                best = max(best, (m["correct"], -m["wrong"], threshold))
        model[arm] = {
            "calibration": cal,
            "threshold": best[-1],
            "validation_hits": max(0, best[0]),
        }
    model["comparator"] = max(ARMS[:2], key=lambda a: model[a]["validation_hits"])
    return model


def hit(p, y):
    return int(p["released"] and p["ranking"][0] == y["target"])


def metrics(predictions, truth):
    pairs = list(zip(predictions, truth, strict=True))
    positives = [(p, t) for p, t in pairs if t["target"] is not None]
    positions = [
        p["ranking"].index(t["target"]) + 1 if p["released"] else 0
        for p, t in positives
    ]
    n = len(positions)
    released = sum(p["released"] for p, t in pairs)
    correct = positions.count(1)
    false = sum(p["released"] for p, t in pairs if t["target"] is None)
    controls = len(pairs) - n
    probabilities = [
        (p["confidence"], int(p["ranking"][0] == t["target"]))
        for p, t in pairs
        if p["confidence"] is not None
    ]
    bins = [[] for _ in range(10)]
    for prob, ok in probabilities:
        bins[min(9, int(prob * 10))].append(prob - ok)
    return {
        "n": n,
        "correct": correct,
        "wrong": released - correct,
        "released": released,
        "recall": correct / n,
        "top3": sum(0 < x <= 3 for x in positions) / n,
        "top5": sum(0 < x <= 5 for x in positions) / n,
        "mrr": mean(1 / x if x else 0 for x in positions),
        "precision": correct / released if released else None,
        "risk": (released - correct) / released if released else None,
        "coverage": released / len(pairs),
        "false": false,
        "controls": controls,
        "control_rate": false / controls,
        "ece": sum(abs(sum(group)) for group in bins) / len(pairs)
        if probabilities
        else None,
        "brier": mean((p - ok) ** 2 for p, ok in probabilities)
        if probabilities
        else None,
    }


def summarize(preds, labels, model):
    arms = {}
    for arm in ARMS:
        decisions = [p[arm] for p in preds]
        arms[arm] = metrics(decisions, labels)
        arms[arm]["systems"] = []
        for system in range(2):
            idx = [i for i, t in enumerate(labels) if t["system"] == system]
            arms[arm]["systems"].append(
                metrics([decisions[i] for i in idx], [labels[i] for i in idx])[
                    "correct"
                ]
            )
        arms[arm]["families"] = {
            k: sum(
                hit(preds[i][arm], t)
                if t["target"] is not None
                else int(preds[i][arm]["released"])
                for i, t in enumerate(labels)
                if t["family"] == k
            )
            for k in FAMILIES
        }
    groups = []
    base = model["comparator"]
    for system in range(2):
        for name in FAMILIES[:8]:
            groups.append(
                [
                    hit(p["hybrid"], t) - hit(p[base], t)
                    for p, t in zip(preds, labels, strict=True)
                    if t["system"] == system and t["family"] == name
                ]
            )
    n = sum(map(len, groups))
    rng = random.Random(17)
    boot = sorted(
        sum(sum(rng.choices(g, k=len(g))) for g in groups) / n for _ in range(10000)
    )
    elapsed = [
        15 * (t - first["start"])
        for p, first in zip(preds, labels, strict=True)
        if first["target"] is not None
        for t in [next((i for i in p["crossings"] if i >= first["start"]), None)]
        if t is not None
    ]
    timings = sorted(p["milliseconds"] for p in preds)
    return {
        "arms": arms,
        "selected": base,
        "difference": sum(map(sum, groups)) / n,
        "ci": [boot[249], boot[9749]],
        "detection_seconds": median(elapsed) if elapsed else None,
        "detection_misses": n - len(elapsed),
        "p95_ms": timings[math.ceil(0.95 * len(timings)) - 1],
        "median_ms": median(timings),
    }


def run(folder):
    from research.experiments.hardening.ranking import signals

    start = time.monotonic()
    cpu = time.process_time()
    if folder.is_relative_to(Path.cwd()) or subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"]
    ):
        raise ValueError("use a clean revision and private destination")
    folder.mkdir(mode=0o700)
    guard(folder, start)
    write(
        folder / "freeze",
        {
            "revision": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "runtime": sys.version,
            "platform": platform.platform(),
            "lock": digest(Path("uv.lock")),
            "pins": {
                p.name: digest(p) for p in ROOT.iterdir() if p.suffix in (".py", ".md")
            },
        },
    )
    seen = set()
    for split in SPLITS:
        views, labels = generate(split)
        for v in views:
            key = hashlib.sha256(json.dumps(v, sort_keys=True).encode()).digest()
            if key in seen:
                raise ValueError("shared episode")
            seen.add(key)
        write(folder / split, views)
        write(folder / (split + ".truth"), labels)
        del views, labels
        guard(folder, start)
    pins = {p.name: digest(p) for p in folder.iterdir()}
    write(folder / "sealed", pins)

    def inputs(name):
        return read(folder / name, pins[name])

    def training(name):
        return [features(v)[1] for v in inputs(name)]

    model = fit(
        training("dev"),
        inputs("dev.truth"),
        training("validation"),
        inputs("validation.truth"),
    )
    write(folder / "model", model)
    guard(folder, start)
    decisions = []
    for i, v in enumerate(inputs("test")):
        if i % 32 == 0:
            guard(folder, start)
        before = time.perf_counter_ns()
        _, s = features(v)
        row: dict[str, object] = {
            arm: predict(
                arm, s[arm], model[arm]["calibration"], model[arm]["threshold"]
            )
            for arm in ARMS
        }
        row["milliseconds"] = (time.perf_counter_ns() - before) / 1e6
        row["crossings"] = [j for j in range(12) if max(signals(v, j)) >= 3]
        decisions.append(row)
    write(folder / "predictions", decisions)
    receipt = {p.name: digest(p) for p in folder.iterdir()}
    write(folder / "receipt", receipt)
    result = score(folder, digest(folder / "receipt"))
    write(folder / "score", result)
    guard(folder, start)
    write(
        folder / "cost",
        {
            "cpu_s": time.process_time() - cpu,
            "wall_s": time.monotonic() - start,
            "peak_bytes": peak_bytes(),
            "free": shutil.disk_usage(folder).free,
        },
    )
    print("receipt", digest(folder / "receipt"), "score", digest(folder / "score"))


def score(folder, pin):
    receipt = read(folder / "receipt", pin)
    expected = (
        {"freeze", "sealed", "model", "predictions"}
        | set(SPLITS)
        | {s + ".truth" for s in SPLITS}
    )
    if set(receipt) != expected or any(
        digest(folder / name) != receipt[name] for name in expected
    ):
        raise ValueError("receipt mismatch")

    def load(name):
        return read(folder / name, receipt[name])

    if load("sealed") != {
        k: receipt[k] for k in expected - {"sealed", "predictions", "model"}
    }:
        raise ValueError("seal mismatch")
    return summarize(load("predictions"), load("test.truth"), load("model"))


if __name__ == "__main__":
    os.umask(0o077)
    cmd, path, *args = sys.argv[1:]
    out = Path(path).resolve()
    if cmd == "run" and not args:
        run(out)
    elif cmd == "verify" and len(args) == 1:
        if score(out, args[0]) != json.loads((out / "score").read_text()):
            raise ValueError("non-reproducing report")
        print("verified")
    else:
        raise ValueError("expected run FOLDER or verify FOLDER RECEIPT_HASH")
