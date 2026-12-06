"""Offline RCAEval feasibility probe. See README.md for the input contract."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score

MANIFEST = json.loads(Path(__file__).with_name("manifest.json").read_text())


def check_member(root, member):
    path = root / member["member"]
    if path.stat().st_size != member["extracted"]:
        raise ValueError(f"Unexpected length for {member['member']}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != member["sha256"]:
        raise ValueError(f"Checksum mismatch for {member['member']}")
    return path


def assess_case(data, onset):
    time = data.pop("time")
    copies = [name for name in data if name.startswith("time.")]
    copies_equal = all(time.equals(data[col]) for col in copies)
    data = data.drop(columns=copies)
    if (
        not time.is_monotonic_increasing
        or not time.is_unique
        or onset not in time.values
    ):
        raise ValueError("Expected unique, ordered timestamps spanning injection")
    if any(
        token in col.lower()
        for col in data
        for token in ("inject_time", "root_cause", "fault_description")
    ):
        raise ValueError("Label-like column in telemetry")
    ninf = int(np.isinf(data.to_numpy()).sum())
    data = data.replace([np.inf, -np.inf], np.nan)
    distinct = data.nunique()
    baseline = data.loc[time < onset]
    event = data.loc[time >= onset]
    fit_end, cal_end = len(baseline) // 2, (3 * len(baseline)) // 4
    fit = baseline.iloc[:fit_end]
    features = fit.columns[fit.nunique() > 1]
    if len(features) == 0:
        raise ValueError("No training-period features vary")
    median = fit[features].median()
    x = data[features].fillna(median)
    model = IsolationForest(
        n_estimators=64, max_samples="auto", random_state=17, n_jobs=1
    )
    model.fit(x.iloc[:fit_end])
    scores = -model.score_samples(x.iloc[fit_end:])
    threshold = np.quantile(scores[: cal_end - fit_end], 0.99)
    normal_scores = scores[cal_end - fit_end : len(baseline) - fit_end]
    event_scores = scores[
        len(baseline) - fit_end : len(baseline) - fit_end + len(normal_scores)
    ]
    observed = np.r_[np.zeros(len(normal_scores)), np.ones(len(event_scores))]
    # Independent descriptive service ranker using the same observed event interval.
    # Exclude a channel when fit-period IQR is zero. Every upstream service competes.
    scale = fit[features].quantile(0.75) - fit[features].quantile(0.25)
    displacement = (
        (event.iloc[: len(event_scores)][features].median() - median).abs()
        / scale.where(scale > 0)
    ).dropna()
    services = displacement.groupby(
        [name.split("_", 1)[0] for name in displacement.index]
    ).max()
    order = sorted(services.index, key=lambda service: (-services[service], service))
    constant = distinct.eq(1)
    all_zero = constant & data.min().eq(0)
    result = {
        "rows": len(time),
        "metrics": len(data.columns),
        "duplicate_clock_fields": len(copies),
        "duplicate_clocks_equal": copies_equal if copies else None,
        "clock_min_step_s": int(time.diff().min()),
        "clock_max_step_s": int(time.diff().max()),
        "clock_unique": bool(time.is_unique),
        "first_time_s": int(time.iloc[0]),
        "last_time_s": int(time.iloc[-1]),
        "normal_rows": len(baseline),
        "post_rows": len(event),
        "null_or_nonfinite": int(data.isna().sum().sum()),
        "cells": int(data.size),
        "infinities": ninf,
        "columns_with_gaps": int(data.isna().any().sum()),
        "all_missing": int(distinct.eq(0).sum()),
        "constant_observed": int(constant.sum()),
        "all_zero_observed": int(all_zero.sum()),
        "features_fit": len(features),
        "fit_rows": fit_end,
        "calibration_rows": cal_end - fit_end,
        "normal_eval_rows": len(normal_scores),
        "post_eval_rows": len(event_scores),
        "false_positive_rows": int((normal_scores > threshold).sum()),
        "positive_post_rows": int((event_scores > threshold).sum()),
        "average_precision_proxy": round(
            float(
                average_precision_score(observed, np.r_[normal_scores, event_scores])
            ),
            6,
        ),
        "rankable_service_prefixes": len(order),
        "all_service_prefixes": len({name.split("_", 1)[0] for name in data}),
    }
    return result, order, {col.split("_", 1)[0] for col in data}


def run(root):
    results = {}
    for sample in MANIFEST["samples"]:
        files = [check_member(root, member) for member in sample["members"]]
        onset = int(next(p for p in files if p.suffix == ".txt").read_text().strip())
        if onset != sample["inject_time"]:
            raise ValueError("Index and archive injection time differ")
        telemetry = pd.read_csv(next(p for p in files if p.suffix == ".csv"))
        result, ranking, service_names = assess_case(telemetry, onset)
        service = sample["service"]  # Only the evaluator sees this field.
        result["gold_service_in_schema"] = service in service_names
        result["gold_rank"] = ranking.index(service) + 1 if service in ranking else None
        results[sample["case"]] = result
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    print(json.dumps(run(parser.parse_args().data_root), indent=2, sort_keys=True))
