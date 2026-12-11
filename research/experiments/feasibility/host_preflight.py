"""Report local capacity and runtime availability without starting a service."""

import argparse
import json
import platform
import shutil
from pathlib import Path

RESERVE_BYTES = 10 * 1024**3


def inspect(volume: Path, planned_bytes: int | None = None) -> dict:
    if planned_bytes is not None and planned_bytes < 0:
        raise ValueError("planned bytes must be nonnegative")
    free = shutil.disk_usage(volume).free
    return {
        "system": platform.system(),
        "architecture": platform.machine(),
        "available_bytes": free,
        "reserve_bytes": RESERVE_BYTES,
        "bytes_above_reserve": free - RESERVE_BYTES,
        "planned_additional_bytes": planned_bytes,
        "projected_reserve_met": None
        if planned_bytes is None
        else free - planned_bytes >= RESERVE_BYTES,
        "runtime_commands_on_path": [
            tool
            for tool in ("container", "docker", "podman", "colima", "limactl", "orbctl")
            if shutil.which(tool)
        ],
        "isolation_and_live_qualification": "unverified",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument(
        "--planned-bytes",
        type=int,
        help="Peak additional allocated bytes on this volume, including staging, guest, images and restore copies",
    )
    args = parser.parse_args()
    print(json.dumps(inspect(args.volume, args.planned_bytes), indent=2))


if __name__ == "__main__":
    main()
