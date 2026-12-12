"""Score a separately frozen seven-arm run. Each pin comes from the evaluator."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

from research.experiments.p4.live_admission import create_file
from research.experiments.p6.paired import paired


def pinned(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("artifact differs from independently frozen digest")
    return json.loads(data)


def detector(cases, results):
    """Onset-only, one affected service per case. Count alerts on observed windows.

    Each case is one service stream on the preregistered decision grid. Never
    bridge a missing time slot. Only measured pre-onset exposure counts as normal.
    """
    keyed = {c["id"]: c for c in cases}
    if not keyed or len(keyed) != len(cases):
        raise ValueError("unique nonempty detector streams required")
    seen = set()
    false = normal_ns = events = hits = failed = 0
    delays = []
    point_tp = point_fp = point_fn = 0
    scored_points = []
    complete_intervals = all("end_ns" in c for c in cases)
    for row in results:
        cid = row["id"]
        if cid not in keyed or cid in seen:
            raise ValueError("unexpected or duplicate detector result")
        seen.add(cid)
        case = keyed[cid]
        grid, stride, onset = case["times_ns"], case["stride_ns"], case["onset_ns"]
        if (
            not grid
            or type(stride) is not int
            or stride <= 0
            or any(type(t) is not int for t in grid)
            or any(b - a < stride for a, b in itertools.pairwise(grid))
            or (
                onset is not None
                and (type(onset) is not int or onset > grid[-1] or onset < grid[0])
            )
        ):
            raise ValueError("invalid observation grid")
        status = row["status"]
        flags = row["alerts_ns"]
        if status not in ("completed", "failed", "timeout", "abstained") or (
            status != "completed" and flags
        ):
            raise ValueError("invalid detector outcome")
        if (
            not isinstance(flags, list)
            or any(type(t) is not int for t in flags)
            or flags != sorted(set(flags))
            or not set(flags) <= set(grid)
        ):
            raise ValueError("unobserved or duplicate alert")
        events += int(onset is not None)
        failed += int(status != "completed")
        # Each timestamp ends one observed stride. Outages count as missed
        # events but contribute no apparently successful alarm-free exposure.
        if status != "completed":
            continue
        end = case.get("end_ns")
        if end is not None and (onset is None or end not in grid or end < onset):
            raise ValueError("invalid observed event end")

        def active(t, onset=onset, end=end):
            return onset is not None and t >= onset and (end is None or t <= end)

        if complete_intervals:
            normal_ns += stride * sum(not active(t) for t in grid)
            if "continuous_scores" in row:
                values = row["continuous_scores"]
                if len(values) != len(grid) or not all(
                    math.isfinite(v) for v in values
                ):
                    raise ValueError("invalid continuous scores")
                scored_points.extend(
                    (v, active(t)) for t, v in zip(grid, values, strict=True)
                )
            point_tp += sum(active(t) for t in flags)
            point_fp += sum(not active(t) for t in flags)
            point_fn += sum(active(t) and t not in flags for t in grid)
        else:
            normal_ns += sum(
                stride if onset is None else max(0, min(stride, onset - (t - stride)))
                for t in grid
            )
        # Match each contiguous prediction to at most one known event.
        runs = []
        for t in flags:
            if not runs or t - runs[-1][-1] != stride:
                runs.append([])
            runs[-1].append(t)
        first_hit = next((t for t in flags if active(t)), None)
        if complete_intervals:
            false += len(runs) - int(first_hit is not None)
        else:
            false += sum(all(not active(t) for t in run) for run in runs)
        if first_hit is not None:
            hits += 1
            delays.append((first_hit - onset) / 1e9)
    if seen != keyed.keys():
        raise ValueError("missing detector stream result")
    hours = normal_ns / 3.6e12

    def ratio(a, b):
        return a / b if b else None

    point_ap = None
    if scored_points and any(label for _, label in scored_points):
        from sklearn.metrics import average_precision_score

        point_ap = float(
            average_precision_score(
                [l for _, l in scored_points], [v for v, _ in scored_points]
            )
        )
    return {
        "eligible_streams": len(cases),
        "failed_or_abstained_streams": failed,
        "events": events,
        "detected_events": hits,
        "event_precision": ratio(hits, hits + false) if complete_intervals else None,
        "event_f1": ratio(2 * hits, events + hits + false)
        if complete_intervals
        else None,
        "point_precision": ratio(point_tp, point_tp + point_fp)
        if complete_intervals
        else None,
        "point_recall": ratio(point_tp, point_tp + point_fn)
        if complete_intervals
        else None,
        "point_f1": ratio(2 * point_tp, 2 * point_tp + point_fp + point_fn)
        if complete_intervals
        else None,
        "point_average_precision": point_ap,
        "missed_events": events - hits,
        "recall": hits / events if events else None,
        "false_alarms": false,
        "normal_service_hours": hours,
        "false_alarms_per_normal_service_hour": false / hours if hours else None,
        "detected_delays_seconds": delays,
    }


def aggregate(design, predictions):
    if set(predictions) != set("ABCDEFG"):
        raise ValueError("seven arm results required")
    costs = {}
    for arm, rows in predictions.items():
        if any(
            type(r["paid_usd"]) not in (float, int)
            or not math.isfinite(r["paid_usd"])
            or r["paid_usd"] != 0
            for r in rows
        ):
            raise ValueError("zero-paid-usage constraint")
        costs[arm] = {
            "records": len(rows),
            "incremental_paid_usd": sum(r["paid_usd"] for r in rows),
        }
    return {
        "detectors": {
            k: detector(design["detector_streams"], predictions[k]) for k in "ABC"
        },
        "diagnosis": paired(
            design["diagnosis_cases"], {k: predictions[k] for k in "DEFG"}
        ),
        "cost": costs,
        "records": predictions,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("design", type=Path)
    p.add_argument("design_sha256", help="from the evaluation-side preregistration")
    p.add_argument("predictions", type=Path)
    p.add_argument(
        "predictions_sha256",
        help="from the sealed prediction receipt, before gold access",
    )
    p.add_argument("private_report", type=Path)
    a = p.parse_args()
    predictions = pinned(a.predictions, a.predictions_sha256)
    report = aggregate(pinned(a.design, a.design_sha256), predictions)
    report.update(
        design_sha256=a.design_sha256, predictions_sha256=a.predictions_sha256
    )
    create_file(
        a.private_report, json.dumps(report, sort_keys=True, allow_nan=False).encode()
    )
