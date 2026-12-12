"""Owned P6 fixture generation, development-only fitting, and label-free inputs."""

import hashlib
import json
import random
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path

import numpy as np
import torch
from sklearn.ensemble import IsolationForest

from aegis.benchmark import autoencoder, choose
from aegis.detection import CHANNELS, causal_windows
from aegis.study import Scenario, observations
from research.experiments.p4.live_admission import create_file

SEED = 612037
SERVICES = [f"s{i}" for i in range(6)]
STRIDE = 15_000_000_000
TIMES = [i * STRIDE for i in range(4, 33)]
ARMS = "ABCDEFG"


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def save(path, value):
    create_file(path, encode(value))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scenarios():
    rng = random.Random(SEED)
    for system in ("violet", "amber"):
        groups = list(product(range(6), range(3)))
        rng.shuffle(groups)
        for i, (target, channel) in enumerate(groups):
            start = datetime(2026, 12, 1, tzinfo=UTC) + timedelta(minutes=20 * i)
            yield Scenario(
                system,
                target,
                channel,
                start,
                "train" if i < 10 else "validation" if i < 14 else "test",
                rng.getrandbits(64),
            )


def values(case):
    windows = causal_windows(
        observations(case), case.start, case.start + timedelta(minutes=8)
    )
    values = np.array([[w.values[f"svc-{i}"] for i in range(6)] for w in windows])
    if values.shape != (29, 6, 3) or not np.isfinite(values).all():
        raise ValueError("fixture schema")
    return values


def truth(case):
    flags = np.zeros((29, 6), dtype=bool)
    flags[17:21, case.target] = True
    return flags


def scores(x, forest, net):
    flat = x.reshape(-1, 3)
    with torch.no_grad():
        t = torch.tensor(flat, dtype=torch.float32)
        neural = (net(t) - t).square().mean(dim=1).numpy()
    shape = x.shape[:-1]
    return [
        abs(x).max(axis=-1),
        -forest.score_samples(flat).reshape(shape),
        neural.reshape(shape),
    ]


def prepare(directory: Path):
    torch.set_num_threads(1)
    cases = list(scenarios())
    train = np.array([values(c)[:17] for c in cases if c.split == "train"]).reshape(
        -1, 3
    )
    valid = [c for c in cases if c.split == "validation"]
    vx = np.array([values(c) for c in valid])
    center = np.median(train, axis=0)
    scale = np.maximum(1.4826 * np.median(abs(train - center), axis=0), [1, 0.001, 1])
    train = (train - center) / scale
    val = (vx - center) / scale
    forest = (
        IsolationForest(n_estimators=64, random_state=17, n_jobs=1)
        .set_params(max_samples=128)
        .fit(train)
    )
    net, _ = autoencoder(train, val[:, :17].reshape(-1, 3), 17, 0.001)
    validation_truth = np.array([truth(c) for c in valid])
    thresholds = [choose(s, validation_truth)[0] for s in scores(val, forest, net)]
    # Validation-only ranker selection. Deterministic ties prefer deviation.
    priors = np.bincount([c.target for c in cases if c.split == "train"], minlength=6)
    prior_order = [SERVICES[i] for i in np.argsort(-priors, kind="stable")]

    def deltas(x):
        return np.round((x[20] - x[0]) / scale, 3)

    def order(delta):
        return [SERVICES[i] for i in np.argsort(-abs(delta).max(axis=1), kind="stable")]

    correct = sum(
        order(deltas(x))[0] == SERVICES[c.target]
        for c, x in zip(valid, vx, strict=True)
    )
    control = sum(prior_order[0] == SERVICES[c.target] for c in valid)
    chosen = "deviation" if correct >= control else "prior"
    design = {"detector_streams": [], "diagnosis_cases": []}
    predictions = {a: [] for a in "ABCD"}
    views = []
    for c in cases:
        if c.split != "test":
            continue
        case_id = sha(encode([c.system, c.seed]))[:16]
        x = values(c)
        delta = deltas(x)
        matrix = {
            service: dict(zip(CHANNELS, map(float, delta[i]), strict=True))
            for i, service in enumerate(SERVICES)
        }
        results = scores((x - center) / scale, forest, net)
        for i, service in enumerate(SERVICES):
            stream = case_id + "-" + service
            design["detector_streams"].append(
                {
                    "id": stream,
                    "times_ns": TIMES,
                    "stride_ns": STRIDE,
                    "onset_ns": TIMES[17] if i == c.target else None,
                    "end_ns": TIMES[20] if i == c.target else None,
                }
            )
            for arm, s, threshold in zip("ABC", results, thresholds, strict=True):
                flags = np.flatnonzero(s[:, i] > threshold)
                predictions[arm].append(
                    {
                        "id": stream,
                        "status": "completed",
                        "alerts_ns": [TIMES[j] for j in flags],
                        "continuous_scores": s[:, i].tolist(),
                        "paid_usd": 0,
                    }
                )
        ranked = order(delta) if chosen == "deviation" else prior_order
        predictions["D"].append(
            {"id": case_id, "status": "ranked", "ranking": ranked, "paid_usd": 0}
        )
        design["diagnosis_cases"].append(
            {
                "id": case_id,
                "group": case_id,
                "system": c.system,
                "truth": SERVICES[c.target],
                "candidates": SERVICES,
            }
        )
        views.append(
            {
                "id": case_id,
                "measurements": matrix,
                "baseline": x[0].tolist(),
                "current": x[20].tolist(),
                "scale": scale.tolist(),
                "trigger_by_cut": bool((results[0][:21] > thresholds[0]).any()),
            }
        )
    save(directory / "case-views.json", views)
    save(directory / "sealed-gold.json", design)
    save(directory / "abcd.json", predictions)
    save(
        directory / "fit.json",
        {
            "seed": SEED,
            "thresholds": thresholds,
            "scale": scale.tolist(),
            "center": center.tolist(),
            "prior_order": prior_order,
            "validation_ranker_top1": [correct, control],
            "selected": chosen,
            "case_view_sha256": sha(encode(views)),
            "design_sha256": sha(encode(design)),
        },
    )
