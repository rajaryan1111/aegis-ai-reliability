"""Run with python -m research.experiments.controlled --help."""

import argparse
import os
import random
import time
from pathlib import Path
from uuid import UUID

from aegis.live.archive import Archive
from aegis.live.viewer import Viewer
from research.experiments.controlled.run import CONDITIONS, collect, replay
from research.experiments.controlled.score import evaluate

ROOT = Path.home() / "AEGIS-private" / "controlled-release"


def main():
    parser = argparse.ArgumentParser(description="Owner-only read-only release lab")
    parser.add_argument("command", choices=["demo", "benchmark", "view", "verify"])
    parser.add_argument("run", type=UUID, nargs="?")
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error("Use an unprivileged account.")
    if (args.command in ("verify", "view")) != (args.run is not None):
        parser.error("Only view and verify require a run UUID.")
    archive = Archive.open(ROOT, args.run) if args.run else Archive.create(ROOT)
    print(f"Local run {archive.id}", flush=True)
    if args.command == "verify":
        packets = replay(archive)
        print(f"Reconstructed and verified {len(packets)} decisions.")
        return
    if args.command == "benchmark":
        order: list[str] = list(CONDITIONS)
        random.SystemRandom().shuffle(order)
        collect(archive, order)
        results = evaluate(archive)
        archive.write("scores", results)
        hits = sum(r["correct"] for r in results["cases"])
        print(
            f"{hits}/{len(order)} first decisions correct. Late decision recovered {results['recovered']}."
        )
        if not results["passed"]:
            raise SystemExit("Acceptance failed. Preserve this capture.")
        return
    with Viewer(archive.directory) as viewer:
        print(f"Open http://127.0.0.1:{viewer.port}/")
        print(f"Use the temporary code in {viewer.code_path}", flush=True)
        if args.command == "demo":
            print(
                "Waiting 15 seconds for sign-in, then collecting locally.", flush=True
            )
            time.sleep(15)
            collect(archive, list(CONDITIONS[:4]), viewer)
        else:
            viewer.update("recorded", replay(archive))
        print(
            "Recorded decisions ready. Ctrl-C stops the viewer. Access expires after 15 minutes.",
            flush=True,
        )
        while time.monotonic() < viewer.expires:
            time.sleep(0.5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped. Any completed evidence remains private.")
