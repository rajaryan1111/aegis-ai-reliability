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


def test_capacity_sampler_uses_only_named_processes_and_explicit_units(
    monkeypatch, tmp_path
):
    from research.experiments.feasibility import host_samples

    seen = []

    def read(cmd, **kwargs):
        seen.append(cmd)
        return (
            "total = 8.00G used = 1.50G free = 6.50G"
            if "vm.swapusage" in cmd
            else " 100 "
        )

    monkeypatch.setattr(host_samples.subprocess, "check_output", read)
    measured = host_samples.sample(tmp_path, [123])
    assert measured["swap_used_bytes"] == int(1.5 * 1024**3)
    assert measured["selected_rss_bytes"] == {"123": 102400}
    assert seen[-1] == ["/bin/ps", "-p", "123", "-o", "rss="]
