"""Invented inputs exercise P6 accounting and software behavior only."""

import copy
import json
from pathlib import Path

import pytest

from research.experiments.p6.cohort import inventory
from research.experiments.p6.paired import paired
from research.experiments.p6.report import aggregate, detector, pinned


def test_exclusions_follow_transitive_families_and_closed_intervals():
    rows = [
        {
            "case": cid,
            "system": sys,
            "suite": "s",
            "root_cause_service": service,
            "fault": "f",
            "time_start": a,
            "time_end": b,
        }
        for cid, sys, service, a, b in [
            ("seen", "one", "x", 0, 10),
            ("repetition", "one", "x", 50, 65),
            ("overlap", "one", "y", 65, 75),
            ("view", "one", "z", 70, 78),
            ("fresh", "one", "w", 90, 95),
            ("separate", "two", "x", 0, 10),
        ]
    ]
    result = inventory(rows, ["seen"])
    assert result["one"]["development_linked_records"] == 4
    assert result["one"]["remaining_candidate_components"] == 1
    assert result["two"]["development_linked_components"] == 0
    with pytest.raises(ValueError):
        inventory(rows, ["unknown"])


def fixture():
    cases = [
        {
            "id": str(i),
            "system": "s",
            "group": str(i),
            "truth": "x",
            "candidates": ["x", "y"],
        }
        for i in range(2)
    ]
    predictions = {
        a: [
            {"id": c["id"], "status": "ranked", "ranking": ["y", "x"], "paid_usd": 0}
            for c in cases
        ]
        for a in "DEFG"
    }
    predictions["G"][0].update(ranking=["x", "y"])
    predictions["G"][1].update(status="failed", ranking=[])
    streams = [
        {"id": "normal", "times_ns": [10, 20, 30], "onset_ns": None, "stride_ns": 10},
        {"id": "event", "times_ns": [10, 20, 30], "onset_ns": 20, "stride_ns": 10},
    ]
    for arm in "ABC":
        predictions[arm] = [
            {
                "id": "normal",
                "status": "completed",
                "alerts_ns": [10, 30],
                "paid_usd": 0,
            },
            {"id": "event", "status": "timeout", "alerts_ns": [], "paid_usd": 0},
        ]
    return {"detector_streams": streams, "diagnosis_cases": cases}, predictions


def test_grouped_paired_uncertainty_and_failed_cases_count():
    design, pred = fixture()
    result = aggregate(design, pred)
    assert result["diagnosis"]["group_bootstrap_95pct_micro"] == [0, 1]
    assert result["diagnosis"]["micro_delta"] == 0.5
    assert result["diagnosis"]["arms"]["G"]["mrr"] == 0.5
    assert result["detectors"]["A"]["missed_events"] == 1
    assert result["detectors"]["A"]["false_alarms"] == 2
    assert result["detectors"]["A"]["normal_service_hours"] == 30 / 3.6e12
    assert result["records"]["G"][1]["status"] == "failed"


@pytest.mark.parametrize(
    "problem",
    [
        "missing_arm",
        "missing_case",
        "duplicate",
        "partial_ranking",
        "paid",
        "unobserved",
    ],
)
def test_incomplete_or_inconsistent_reports_fail_closed(problem):
    design, pred = fixture()
    if problem == "missing_arm":
        del pred["F"]
    if problem == "missing_case":
        pred["E"].pop()
    if problem == "duplicate":
        pred["F"].append(copy.copy(pred["F"][0]))
    if problem == "partial_ranking":
        pred["D"][0]["ranking"] = ["x"]
    if problem == "paid":
        pred["B"][0]["paid_usd"] = 1
    if problem == "unobserved":
        pred["A"][0]["alerts_ns"] = [9]
    with pytest.raises(ValueError):
        aggregate(design, pred)


def test_zero_exposure_and_single_cluster_uncertainty_are_unavailable():
    design, pred = fixture()
    for c in design["diagnosis_cases"]:
        c["group"] = "same"
    assert (
        paired(design["diagnosis_cases"], {k: pred[k] for k in "DEFG"})[
            "group_bootstrap_95pct_micro"
        ]
        is None
    )
    stream = {**design["detector_streams"][0], "times_ns": [10], "onset_ns": 10}
    result = detector(
        [stream], [{"id": "normal", "status": "timeout", "alerts_ns": []}]
    )
    assert result["false_alarms_per_normal_service_hour"] is None


def test_input_hash_checked_before_decoding(tmp_path: Path):
    p = tmp_path / "sealed.json"
    p.write_bytes(json.dumps({}).encode())
    with pytest.raises(ValueError, match="digest"):
        pinned(p, "0" * 64)
