"""Bounded CPU-only development study. Run with python -m aegis.benchmark."""

import copy
import hashlib
import json
import math
import resource
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import torch
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from torch import nn

from aegis.detection import rank
from aegis.study import design, simulate


def outcomes(scores, truth, threshold):
    """Score contiguous events independently per case and service."""
    if not np.isfinite(scores).all() or not np.isfinite(threshold):
        raise ValueError("nonfinite score or threshold")
    onsets = truth & ~np.pad(truth[:, :-1], ((0, 0), (1, 0), (0, 0)))
    if (onsets.sum(axis=1) > 1).any() or not truth.any() or truth.all():
        raise ValueError(
            "requires normal exposure and a single event per affected stream"
        )
    flags = scores > np.float64(threshold)
    starts = flags & ~np.pad(flags[:, :-1], ((0, 0), (1, 0), (0, 0)))
    detected = (flags & truth).any(axis=1)
    hits = int(detected.sum())
    false = int(starts.sum()) - hits
    total = int(truth.any(axis=1).sum())
    hours = float((~truth).sum()) * 15 / 3600
    delays = []
    for case, start, service in np.argwhere(onsets):
        matches = np.flatnonzero((flags & truth)[case, :, service])
        delays.append(int(matches[0] - start + 1) * 15 if matches.size else None)
    observed = [d for d in delays if d is not None]
    tp = int((flags & truth).sum())
    positives = int(truth.sum())
    predicted = int(flags.sum())
    return {
        "point_precision": tp / predicted if predicted else None,
        "point_recall": tp / positives,
        "point_f1": 2 * tp / (positives + predicted),
        "event_precision": hits / (hits + false) if hits + false else None,
        "misses": total - hits,
        "delays_seconds": delays,
        "delay_p50_p95": np.quantile(observed, [0.5, 0.95]).tolist()
        if observed
        else None,
        "hits": hits,
        "events": total,
        "false_alarms": false,
        "normal_service_hours": hours,
        "false_per_hour": false / hours,
        "event_recall": hits / total,
        "event_f1": 2 * hits / (hits + false + total),
    }


def choose(scores, truth):
    # Strict comparison needs a finite threshold below the minimum for all-positive.
    thresholds = np.unique(scores).tolist()
    if thresholds:
        lower = math.nextafter(float(thresholds[0]), -math.inf)
        if math.isfinite(lower):
            thresholds.insert(0, lower)
    best = None
    for threshold in thresholds:
        measures = outcomes(scores, truth, float(threshold))
        if measures["false_per_hour"] > 1:
            continue
        key = (measures["event_recall"], -measures["false_alarms"], float(threshold))
        if best is None or key > best[0]:
            best = (key, measures)
    if best is None:
        raise ValueError("no admissible threshold")
    return best[0][-1], best[1]


def autoencoder(train, validation, seed, rate):
    torch.manual_seed(seed)
    model = nn.Sequential(
        nn.Linear(3, 32),
        nn.ReLU(),
        nn.Linear(32, 8),
        nn.ReLU(),
        nn.Linear(8, 32),
        nn.ReLU(),
        nn.Linear(32, 3),
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=rate)
    samples = torch.tensor(train, dtype=torch.float32)
    check = torch.tensor(validation, dtype=torch.float32)
    best = float("inf")
    weights = None
    waiting = 0
    trace = []
    for _ in range(20):
        for index in torch.randperm(len(samples)).split(32):
            batch = samples[index]
            loss = (model(batch) - batch).square().mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        with torch.no_grad():
            observed = float((model(check) - check).square().mean())
        trace.append(observed)
        if observed < best:
            best = observed
            weights = copy.deepcopy(model.state_dict())
            waiting = 0
        else:
            waiting += 1
            if waiting >= 3:
                break
    if weights is None:
        raise ValueError("nonfinite validation loss")
    model.load_state_dict(weights)
    model.eval()
    return model, trace


def localization(cases, windows, center, scale):
    """Fixed oracle cutoff; truth is used only to fit controls or grade a ranking."""
    labels = np.array([c.target for c in cases[:10]])
    inputs = np.tile(np.eye(6), (len(labels), 1))
    binary = (labels[:, None] == np.arange(6)).astype(int).ravel()
    classifier = LogisticRegression().fit(inputs, binary)
    prior = np.bincount(labels, minlength=6)
    name_only = classifier.predict_proba(np.eye(6))[:, 1]
    ranks = {"prior": [], "identity": [], "deviation": []}
    for i in range(14, len(cases)):
        window = windows[i][20]  # first cut is 60 s, index 20 is 360 s
        centers = dict.fromkeys(window.values, center)
        scales = dict.fromkeys(window.values, scale)
        candidates = rank(window, centers, scales)
        target = cases[i].target
        for method, values in (("prior", prior), ("identity", name_only)):
            order = np.argsort(-values, kind="stable").tolist()
            ranks[method].append(order.index(target) + 1)
        ranks["deviation"].append(
            [x.service for x in candidates].index(f"svc-{target}") + 1
        )
    return {
        k: {
            "ranks": v,
            "top1": v.count(1) / len(v),
            "top3": sum(r <= 3 for r in v) / len(v),
            "top5": sum(r <= 5 for r in v) / len(v),
            "avg_at_5": sum(max(0, 6 - r) for r in v) / (5 * len(v)),
            "mrr": float(np.mean(1 / np.array(v))),
        }
        for k, v in ranks.items()
    }


def study(cases):
    windows = [simulate(c) for c in cases]
    x = np.array(
        [[list(w.values.values()) for w in group] for group in windows], dtype=float
    )
    if x.shape != (18, 29, 6, 3) or not np.isfinite(x).all():
        raise ValueError("this study requires complete synthetic windows")
    truth = np.zeros(x.shape[:-1], dtype=bool)
    for i, c in enumerate(cases):
        truth[i, 17:21, c.target] = True
    # Use only the pre-shift prefix. Overlapping post-shift windows cannot enter fit.
    normal = x[:10, :17].reshape(-1, 3)
    center = np.median(normal, axis=0)
    scale = np.maximum(1.4826 * np.median(abs(normal - center), axis=0), [1, 0.001, 1])
    z = (x - center) / scale
    train = z[:10, :17].reshape(-1, 3)
    check = z[10:14, :17].reshape(-1, 3)
    flat = z[10:].reshape(-1, 3)
    results = []

    def report(method, seed, config, scores, started):
        scored = scores.reshape(8, 29, 6)
        threshold, validation = choose(scored[:4], truth[10:14])
        dev = outcomes(scored[4:], truth[14:], threshold)
        dev["average_precision"] = float(
            average_precision_score(truth[14:].ravel(), scored[4:].ravel())
        )
        results.append(
            {
                "method": method,
                "seed": seed,
                "config": config,
                "threshold": threshold,
                "validation": validation,
                "development": dev,
                "elapsed_seconds": round(time.monotonic() - started, 4),
            }
        )

    report("robust", None, {}, abs(flat).max(axis=1), time.monotonic())
    for seed in (17, 29, 43):
        for trees in (64, 128):
            for cap in (128, 256):
                started = time.monotonic()
                forest = IsolationForest(
                    n_estimators=trees, n_jobs=1, random_state=seed
                )
                forest.set_params(max_samples=cap)
                forest.fit(train)
                report(
                    "isolation_forest",
                    seed,
                    {"trees": trees, "sample_cap": cap},
                    -forest.score_samples(flat),
                    started,
                )
        for rate in (0.001, 0.0003):
            started = time.monotonic()
            model, trace = autoencoder(train, check, seed, rate)
            with torch.no_grad():
                t = torch.tensor(flat, dtype=torch.float32)
                scores = (model(t) - t).square().mean(dim=1).numpy()
            report(
                "autoencoder",
                seed,
                {
                    "rate": rate,
                    "validation_mse": trace,
                    "parameters": sum(p.numel() for p in model.parameters()),
                },
                scores,
                started,
            )
    # Per-seed selection uses only the validation record. Ties retain grid order.
    for method, seed in {(r["method"], r["seed"]) for r in results}:
        group = [r for r in results if (r["method"], r["seed"]) == (method, seed)]
        selected = max(
            group,
            key=lambda r: (
                r["validation"]["event_recall"],
                -r["validation"]["false_alarms"],
            ),
        )
        for record in group:
            record["selected"] = record is selected
    return {
        "candidate_count": 6,
        "features_sha256": hashlib.sha256(x.astype("<f8").tobytes()).hexdigest(),
        "center": center.tolist(),
        "scale": scale.tolist(),
        "runs": results,
        "ranking": localization(cases, windows, center, scale),
    }


def main():
    started = time.monotonic()
    torch.set_num_threads(1)
    cases = design()
    manifest = [asdict(case) for case in cases]
    root = Path(__file__).resolve().parents[1]
    report = {
        "profile": "synthetic-development-only",
        "manifest": manifest,
        "manifest_sha256": hashlib.sha256(
            json.dumps(manifest, default=str, sort_keys=True).encode()
        ).hexdigest(),
        "lock_sha256": hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest(),
        "systems": {
            system: study([c for c in cases if c.system == system])
            for system in ("alpha", "beta")
        },
    }
    report["elapsed_seconds_excluding_imports"] = round(time.monotonic() - started, 4)
    report["peak_process_rss_bytes"] = resource.getrusage(
        resource.RUSAGE_SELF
    ).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    print(json.dumps(report, default=str, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
