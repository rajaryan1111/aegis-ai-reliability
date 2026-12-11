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


def test_guest_budget_uses_runtime_data_volume(tmp_path, monkeypatch):
    from collections import namedtuple

    from research.experiments.p4 import qualify_host

    volume = tmp_path / "vm data"
    volume.mkdir()
    output = tmp_path / "report"
    monkeypatch.setattr(
        qualify_host.subprocess,
        "check_output",
        lambda *a, **kw: f"paths.appRoot   {volume}\n",
    )
    usage = namedtuple("Usage", ["free"])
    monkeypatch.setattr(
        qualify_host, "disk_usage", lambda p: usage((9 if p == volume else 100) * 2**30)
    )
    import pytest

    with pytest.raises(ValueError, match="insufficient_workspace"):
        qualify_host.qualify(output)
    assert not output.exists()


def test_capacity_sampler_takes_one_scoped_process_snapshot(monkeypatch, tmp_path):
    from research.experiments.p4 import qualify_host

    calls = []
    listing = (
        "1 32 /unrelated/process\n"
        "17 2048 /usr/local/bin/container-apiserver\n"
        "25 111 /usr/local/libexec/container/runtime\n"
        "42 4096 /System/Some Path/com.apple.Virtualization.VirtualMachine\n"
    )

    def read(cmd, **kwargs):
        calls.append(cmd)
        return "used = 1.50G" if "vm.swapusage" in cmd else listing

    monkeypatch.setattr(qualify_host.subprocess, "check_output", read)
    result = qualify_host.runtime_sample(tmp_path)
    assert result["selected_rss_bytes"] == {
        "17": 2048 * 1024,
        "25": 111 * 1024,
        "42": 4096 * 1024,
    }
    assert result["swap_used_bytes"] == int(1.5 * 1024**3)
    assert result["free_bytes"] > 0
    assert len(calls) == 2
    listing = "1 32 /unrelated/process\n"
    with pytest.raises(RuntimeError, match="runtime_processes_unavailable"):
        qualify_host.runtime_sample(tmp_path)
