from types import SimpleNamespace

import pytest

from research.experiments.feasibility import host_preflight as host


def test_runtime_presence_and_capacity_are_separate_from_qualification(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(
        host.shutil,
        "disk_usage",
        lambda volume: SimpleNamespace(free=host.RESERVE_BYTES + 100),
    )
    monkeypatch.setattr(
        host.shutil,
        "which",
        lambda tool: "/example/container" if tool == "container" else None,
    )
    report = host.inspect(tmp_path, 100)
    assert report["runtime_commands_on_path"] == ["container"]
    assert (
        report["projected_reserve_met"]
        and report["isolation_and_live_qualification"] == "unverified"
    )
    assert host.inspect(tmp_path, 101)["projected_reserve_met"] is False
    assert host.inspect(tmp_path)["projected_reserve_met"] is None
    with pytest.raises(ValueError):
        host.inspect(tmp_path, -1)
