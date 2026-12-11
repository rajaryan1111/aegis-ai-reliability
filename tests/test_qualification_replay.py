"""Explicit native graph profile for the committed guest measurement record."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from research.experiments.p4.qualification_replay import investigate_probe, packet


def test_captured_workload_flows_through_scoped_investigation(db_roles, tmp_path):
    raw = (
        Path(__file__).parents[1]
        / "research/experiments/p4/qualification_observations.jsonl"
    ).read_bytes()
    meta = json.loads(
        (
            Path(__file__).parents[1]
            / "research/experiments/p4/qualification_capture.json"
        ).read_bytes()
    )
    assert hashlib.sha256(raw).hexdigest() == meta["observations_sha256"]
    acquired = datetime.fromisoformat(meta["acquired_at"])
    result = investigate_probe(db_roles, tmp_path, raw, acquired)
    assert result["observation"] == "supported" and result["cause"] == "abstained"
    assert result["candidates"][0]["service"] == "checkout"
    assert result["evidence"]["availability_basis"] == "measured"
    assert result["permitted_actions"] == []
    lines = raw.splitlines()
    with pytest.raises(ValueError, match="incomplete_trial"):
        packet(b"\n".join(lines[:-1]), acquired)
    row = json.loads(lines[1])
    row["observed_epoch"] += 8
    with pytest.raises(ValueError, match="irregular_minute"):
        packet(b"\n".join([lines[0], json.dumps(row).encode(), *lines[2:]]), acquired)


def test_capacity_capture_rejects_swap_growth_and_wrong_workload():
    from research.experiments.p4.qualify_host import validate_capture

    folder = Path(__file__).parents[1] / "research/experiments/p4"
    data = (folder / "qualification_observations.jsonl").read_bytes()
    metadata = json.loads((folder / "qualification_capture.json").read_bytes())
    acquired = datetime.fromisoformat(metadata["acquired_at"])
    rows = [{"swap_used_bytes": 5}, {"swap_used_bytes": 5}]
    assert len(validate_capture(data, rows, acquired)) == 10
    with pytest.raises(ValueError, match="host_swap_growth"):
        validate_capture(data, [*rows, {"swap_used_bytes": 6}], acquired)
    windows = [json.loads(line) for line in data.splitlines()]
    windows[0]["errors"] = 1
    with pytest.raises(ValueError, match="unexpected_workload"):
        validate_capture(
            b"\n".join(json.dumps(w).encode() for w in windows), rows, acquired
        )
