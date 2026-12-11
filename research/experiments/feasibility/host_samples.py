"""Read-only macOS T17 sampler. Emits JSON lines; does not start or qualify a VM."""

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from shutil import disk_usage

from research.experiments.feasibility.host_preflight import RESERVE_BYTES


def sample(volume, pids):
    swap = subprocess.check_output(
        ["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True
    )
    match = re.search(r"used\s*=\s*([0-9.]+)([KMGT])", swap)
    if match is None:
        raise RuntimeError("unknown swap units")
    swap_bytes = int(float(match[1]) * 1024 ** ("KMGT".index(match[2]) + 1))
    rss = {}
    for pid in pids:
        result = subprocess.check_output(
            ["/bin/ps", "-p", str(pid), "-o", "rss="], text=True
        )
        rss[str(pid)] = int(result.strip()) * 1024
    return {
        "free_bytes": disk_usage(volume).free,
        "swap_used_bytes": swap_bytes,
        "selected_rss_bytes": rss,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume", type=Path)
    parser.add_argument("--pid", type=int, action="append", default=[])
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    if args.seconds < 0 or any(pid <= 0 for pid in args.pid):
        parser.error("invalid duration or PID")
    start = time.monotonic()
    while True:
        reading = sample(args.volume, args.pid)
        elapsed = time.monotonic() - start
        print(json.dumps({"elapsed_seconds": elapsed, **reading}), flush=True)
        if reading["free_bytes"] < RESERVE_BYTES:
            raise SystemExit("disk reserve breached")
        if elapsed >= args.seconds:
            return
        time.sleep(min(5, args.seconds - elapsed))


if __name__ == "__main__":
    main()
