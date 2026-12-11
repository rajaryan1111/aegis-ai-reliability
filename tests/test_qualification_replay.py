"""Explicit native graph profile for the committed guest measurement record."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from research.experiments.p4.qualification_replay import investigate_probe, packet


def test_captured_workload_flows_through_scoped_investigation(db_roles, tmp_path):
    pytest.importorskip("langgraph.graph")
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
