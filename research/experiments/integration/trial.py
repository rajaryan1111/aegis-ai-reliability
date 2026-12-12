"""One Mac acceptance capture including Chrome, the lab, browser driver and viewer."""

import json
import os
import selectors
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from uuid import UUID

from aegis.live.__main__ import ROOT
from aegis.live.archive import Archive, write_private
from aegis.live.ledger import load_snapshot, read_private, signed, verified
from aegis.live.measures import chart
from aegis.live.session import digest, restore
from aegis.live.viewer import Viewer
from research.experiments.controlled.run import swap
from research.experiments.integration.lab import collect
from research.experiments.responders import dry_run

EXPECTED = {
    "release": "release",
    "shared": "dependency",
    "healthy": "healthy",
    "cascade": "dependency",
    "noisy": "healthy",
    "missing": "abstain",
    "delayed": "abstain",
    "incorrect": "abstain",
    "incomplete": "abstain",
    "stale": "abstain",
    "outage": "abstain",
}


def tree(text: str, pid: int, totals: dict) -> tuple[int, int]:
    processes = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        task, parent, rss, stamp = parts
        processes[int(task)] = (int(parent), int(rss), stamp)
    family = {pid}
    while (
        extra := {n for n, (parent, _, _) in processes.items() if parent in family}
        - family
    ):
        family.update(extra)
    memory = 0
    for n in family:
        _, rss, stamp = processes[n]
        seconds = 0.0
        for part in stamp.split(":"):
            seconds = seconds * 60 + float(part)
        totals[n] = max(totals.get(n, 0), seconds)
        memory += rss * 1024
    return memory, len(family)


def disk(path: Path):
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).lstat().st_size
            except FileNotFoundError:
                continue
    return total


def measure(stop: Event, profile: Path, stats: dict):
    totals = {}
    try:
        while not stop.is_set():
            snapshot = subprocess.check_output(
                ["/bin/ps", "-axo", "pid=,ppid=,rss=,time="], timeout=3, text=True
            )
            memory, count = tree(snapshot, os.getpid(), totals)
            stats["samples"] += 1
            stats["peak_rss"] = max(stats["peak_rss"], memory)
            stats["peak_processes"] = max(stats["peak_processes"], count)
            stats["temp_bytes"] = max(stats["temp_bytes"], disk(profile))
            stats["sampled_cpu_seconds"] = sum(totals.values())
            if memory > 2 * 1024**3:
                stats["failed"] = "RSS limit"
                stop.set()
            stop.wait(0.25)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        stats["failed"] = type(exc).__name__
        stop.set()


def capture():
    if os.geteuid() == 0 or sys.platform != "darwin":
        raise SystemExit(
            "This measurement profile requires the unprivileged target Mac."
        )
    a = Archive.create(ROOT)
    print(f"Private capture {a.id}", flush=True)
    stats = {
        "peak_rss": 0,
        "samples": 0,
        "peak_processes": 0,
        "temp_bytes": 0,
        "swap_before": swap(),
    }
    start = time.monotonic()
    with TemporaryDirectory(dir=ROOT) as scratch:
        done = Event()
        monitor = Thread(target=measure, args=(done, Path(scratch), stats))
        monitor.start()
        try:
            with (
                Viewer(a.directory) as viewer,
                viewer.code_path.open("rb") as grant,
                subprocess.Popen(
                    [
                        "node",
                        str(Path(__file__).with_name("observe.mjs")),
                        f"http://127.0.0.1:{viewer.port}",
                    ],
                    env={**os.environ, "TMPDIR": scratch},
                    stdin=grant,
                    stdout=subprocess.PIPE,
                    text=True,
                ) as browser,
            ):
                try:
                    assert browser.stdout
                    with selectors.DefaultSelector() as selector:
                        selector.register(browser.stdout, selectors.EVENT_READ)
                        if (
                            not selector.select(30)
                            or browser.stdout.readline().strip() != "ready"
                        ):
                            raise RuntimeError("browser not ready")
                    collect(a, viewer=viewer, stop=done)
                    if (
                        browser.wait(timeout=20) != 0
                        or browser.stdout.readline().strip() != "recorded"
                    ):
                        raise RuntimeError("browser verification failed")
                    stats["browser"] = "live-to-recorded"
                finally:
                    if browser.poll() is None:
                        browser.terminate()
        finally:
            done.set()
            monitor.join()
            stats["wall_s"] = time.monotonic() - start
            stats["swap_after"] = swap()
            stats["evidence_bytes"] = disk(a.directory)
            write_private(a.directory / "system", signed(a.id, a.key, stats))
    if stats.get("failed") or not stats["samples"]:
        raise RuntimeError("resource sampling failed")
    print(json.dumps(stats))


def grade(a: Archive):
    packets = restore(a)
    plan = a.read("plan")
    order = plan["order"]
    if (
        digest(plan) != a.read("scores")["plan_digest"]
        or sorted(order) != sorted(EXPECTED)
        or len(packets) != len(order) + 1
    ):
        raise ValueError("incomplete capture")
    tasks = []
    key = {}
    scores = []
    traces = set()
    for item, p in zip(a.read("receipt")["items"], packets, strict=True):
        name = order[p["case"] - 1]
        data = verified(
            a.id, a.key, read_private(a.directory / f"input-{item['seq']:02d}")
        )
        cut = load_snapshot(a.directory, a.id, a.key, data["snapshot"])
        expected = "release" if p["version"] == 2 else EXPECTED[name]
        if p["version"] == 1:
            traces.update(row.observation.trace for row in cut.rows)
        if name in ("release", "shared", "missing"):
            tasks.append({**p, "chart": chart(cut)})
            key[p["id"]] = EXPECTED[name]
        scores.append(
            {
                "condition": name,
                "revision": p["version"],
                "outcome": p["outcome"],
                "correct": p["outcome"] == expected,
                "observations": p["received"],
                "statuses": [s["status"] for s in p["sources"]],
                "edges": len(p["edges"]),
            }
        )
    write_private(a.directory / "judgments", signed(a.id, a.key, {"rows": scores}))
    print(json.dumps({"traces": len(traces), "rows": scores}))
    if not all(s["correct"] for s in scores):
        raise SystemExit("Acceptance failure retained.")
    report = dry_run(tasks, key, a.directory / "rehearsal")
    print(
        json.dumps(
            {
                "origin": report["origin"],
                "assigned": report["assigned"],
                "arms": {
                    arm: {k: row[k] for k in ("n", "unsafe", "timeouts", "invalid")}
                    for arm, row in report["arms"].items()
                },
            }
        )
    )


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "capture":
        capture()
    elif len(sys.argv) == 3 and sys.argv[1] == "grade":
        grade(Archive.open(ROOT, UUID(sys.argv[2])))
    else:
        raise SystemExit("Use capture or grade RUN_UUID")
