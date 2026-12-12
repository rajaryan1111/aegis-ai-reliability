import pytest

from aegis.live.ledger import SERVICES, Observation
from research.experiments.diagnostics.compare import calibration, interval, rank_local


def chain(wait):
    parent = ""
    rows = {}
    for i, service in enumerate(SERVICES):
        span = f"{i + 1:016x}"
        rows[service] = [
            Observation(
                service, "v1", i, sum(wait[i:]) * 10**6, False, "a" * 32, span, parent
            )
        ]
        parent = span
    return rows


def test_exclusive_time_and_denial():
    before = chain([3, 2, 1])
    after = chain([3, 32, 50])
    assert rank_local(before, after) == ["inventory", "checkout", "gateway"]
    after["inventory"] = []
    with pytest.raises(ValueError):
        rank_local(before, after)


def test_reliability_bins_include_one():
    assert interval(0, 0) is None
    limits = interval(1, 1)
    assert limits is not None
    assert limits[0] == pytest.approx(0.20654, abs=0.001)
    row = calibration([(1, True), (0.75, False), (0.5, True), (0.25, False)])
    assert row["bins"] == [1, 1, 1, 1]
    assert row["ece"] == pytest.approx(0.375)
    assert row["brier"] == pytest.approx(0.21875)


def test_abstaining_on_every_incident_fails_release_gate():
    from research.experiments.diagnostics.score import EXPECTED, summarize

    rows = [
        {
            "family": family,
            "target": target,
            "lead": lead,
            "version": 1,
            "outcome": "abstain",
            "actual": None,
            "correct": target == "abstain",
            "detected": target != "healthy",
            "monitor": "ok",
            "cited": True,
            "elapsed_ms": 1,
            "compute_ms": 1,
            "onset_ms": None,
        }
        for family, (target, lead) in EXPECTED.items()
    ]
    result = summarize(rows)
    assert not result["passed"]
    assert result["metrics"]["precision"] == [0, 0, None]
    assert result["metrics"]["wrong_holds"][:2] == [7, 7]
