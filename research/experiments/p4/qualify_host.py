"""Measure the complete networkless checkout workload on Apple Container."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from shutil import disk_usage
from uuid import uuid4

from research.experiments.feasibility.host_preflight import RESERVE_BYTES
from research.experiments.feasibility.host_samples import sample

IMAGE = "docker.io/library/python@sha256:a190708a2dec1bd18b1decb539f8e8f5407abaa9bf39cacda583f7f8c11db322"


def runtime_pids():
    rows = subprocess.check_output(["/bin/ps", "-axo", "pid=,comm="], text=True)
    return [
        int(pid)
        for row in rows.splitlines()
        if row.strip()
        for pid, command in [row.strip().split(maxsplit=1)]
        if command.startswith(
            ("/usr/local/libexec/container/", "/usr/local/bin/container-apiserver")
        )
        or command.endswith("/com.apple.Virtualization.VirtualMachine")
    ]


def validate_capture(data, rows, acquired):
    from research.experiments.p4.qualification_replay import packet

    # Apply the same clock, completeness and request checks as the actual importer.
    packet(data, acquired)
    windows = [json.loads(line) for line in data.splitlines()]
    if [w["errors"] for w in windows] != [0] * 5 + [60] * 5:
        raise ValueError("unexpected_workload")
    if any(not 0 < w["memory_peak_bytes"] <= 256 * 2**20 for w in windows):
        raise ValueError("guest_memory_limit")
    if rows[-1]["swap_used_bytes"] > rows[0]["swap_used_bytes"]:
        raise ValueError("host_swap_growth")
    return windows


def qualify(directory):
    # Budget image unpacking and transient VM data in addition to the reserve.
    info = subprocess.check_output(
        ["container", "system", "status"], text=True, timeout=10
    )
    roots = [
        line.split(None, 1)[1]
        for line in info.splitlines()
        if line.split()[:1] == ["paths.appRoot"]
    ]
    if (
        len(roots) != 1
        or not Path(roots[0]).is_absolute()
        or not Path(roots[0]).is_dir()
    ):
        raise ValueError("runtime_data_volume_unknown")
    volume = Path(roots[0])
    if (
        min(disk_usage(directory.parent).free, disk_usage(volume).free)
        < RESERVE_BYTES + 512 * 2**20
    ):
        raise ValueError("insufficient_workspace")
    directory.mkdir(mode=0o700)
    name = "aegis-measure-" + uuid4().hex[:12]
    source = Path(__file__).with_name("qualification_guest.py").read_text()
    start = time.monotonic()
    rows: list[dict] = [dict(elapsed=0.0, **sample(volume, runtime_pids()))]
    samples = (directory / "samples.jsonl").open("x", buffering=1)
    samples.write(json.dumps(rows[0]) + "\n")
    started = False
    try:
        subprocess.run(
            [
                "container",
                "run",
                "-d",
                "--progress",
                "none",
                "--name",
                name,
                "--network",
                "none",
                "--no-dns",
                "--read-only",
                "--cap-drop",
                "ALL",
                "--user",
                "65534:65534",
                "--cpus",
                "1",
                "--memory",
                "256M",
                "--tmpfs",
                "/tmp",
                IMAGE,
                "python",
                "-I",
                "-B",
                "-c",
                source,
            ],
            check=True,
            timeout=60,
        )
        started = True
        while True:
            try:
                reading = sample(volume, runtime_pids())
            except subprocess.CalledProcessError:
                # A VM process can exit between listing its PID and measuring it.
                reading = sample(volume, runtime_pids())
            rows.append(dict(elapsed=time.monotonic() - start, **reading))
            rows[-1]["free_bytes"] = min(
                reading["free_bytes"], disk_usage(directory).free
            )
            samples.write(json.dumps(rows[-1]) + "\n")
            if rows[-1]["free_bytes"] < RESERVE_BYTES:
                raise RuntimeError("reserve_breached")
            if rows[-1]["elapsed"] > 660:
                raise TimeoutError("workload_deadline")
            config = json.loads(
                subprocess.check_output(["container", "inspect", name], timeout=10)
            )[0]
            if config["status"]["state"] == "stopped":
                break
            time.sleep(5)
        data = subprocess.check_output(["container", "logs", name], timeout=10)
        (directory / "observations.jsonl").write_bytes(data)
        (directory / "runtime.json").write_text(json.dumps(config, indent=2))
        windows = validate_capture(data, rows, datetime.now(UTC))
        print(
            json.dumps(
                {
                    "requests": sum(w["requests"] for w in windows),
                    "host_seconds": rows[-1]["elapsed"],
                    "samples": len(rows),
                    "min_free_bytes": min(r["free_bytes"] for r in rows),
                    "peak_selected_rss_bytes": max(
                        sum(r["selected_rss_bytes"].values()) for r in rows
                    ),
                    "swap_delta_bytes": rows[-1]["swap_used_bytes"]
                    - rows[0]["swap_used_bytes"],
                    "observations_sha256": hashlib.sha256(data).hexdigest(),
                }
            )
        )
    finally:
        samples.close()
        if started:
            subprocess.run(
                ["container", "stop", name],
                stdout=subprocess.DEVNULL,
                check=False,
                timeout=30,
            )
            subprocess.run(["container", "delete", name], check=True, timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_private_directory", type=Path)
    os.umask(0o077)
    qualify(parser.parse_args().new_private_directory)
