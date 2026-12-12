"""A fresh paired comparison. A signed receipt seals each split before judging."""

import json
import os
import secrets
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path
from statistics import median
from threading import Event, Thread
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import read_private, signed, verified
from research.experiments.completion.sidecar import assess
from research.experiments.replication.capture import GRAPHS, MS, collect
from research.experiments.replication.orders import Orders
from research.experiments.replication.score import judge, metrics
from research.experiments.stack.sustain import resources

FAMILIES = (
    "weak",
    "contention",
    "release",
    "dependency",
    "coincident",
    "noisy",
    "healthy",
    "offset",
    "dual",
    "missing",
    "hidden",
)
ROOT = Path.home() / "AEGIS-private" / "completion-study"


def draw(split):
    rng = secrets.SystemRandom()
    cells = (
        [(g, f) for g in GRAPHS for f in FAMILIES] * 2
        if split == "sealed"
        else [
            ("chain" if split == "development" else "fan", f)
            for f in ("healthy", "weak", "contention", "release")
        ]
    )
    rng.shuffle(cells)
    return [
        {
            "graph": g,
            "family": f,
            "penalty": rng.randint(60, 85),
            "wait": rng.randint(30, 48),
            "weak": rng.randint(12, 20),
            "v2": [8 + 2 * i + rng.randrange(2) for i in range(4)],
        }
        for g, f in cells
    ]


def fingerprint(path):
    return sha256(read_private(path)).hexdigest()


def capture(split):
    root = ROOT / split
    root.mkdir(mode=0o700, parents=True)
    a = Archive.create(root)
    cases = draw(split)
    a.write("plan", {"split": split, "cases": cases})
    done, stop = Event(), Event()
    stats: list[dict] = []
    watcher = Thread(target=resources, args=(done, stop, root, stats))
    watcher.start()
    items = {}
    began = time.monotonic()
    try:
        with (
            Orders(measure_waits=True) as app,
            subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    str(Path(__file__).with_name("sidecar.py").resolve()),
                ],
                cwd=root,
                env={"PYTHONDONTWRITEBYTECODE": "1"},
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            ) as worker,
        ):
            try:
                if worker.stdin is None or worker.stdout is None or app.waits is None:
                    raise RuntimeError("capture setup")
                for n, spec in enumerate(cases):
                    if stop.is_set() or time.monotonic() - began > 300:
                        raise RuntimeError("resource budget")
                    app.waits.clear()
                    hidden = spec["family"] == "hidden"
                    origin, switch, total, rows, late = collect(
                        app, {**spec, "family": "contention"} if hidden else spec
                    )
                    if late or len(app.waits) != 16:
                        raise ValueError("unexpected trace schedule")
                    inputs = {
                        "observed": {
                            "rows": rows,
                            "switch": (switch - origin) / MS,
                            "cutoff": (time.time_ns() - origin) / MS,
                        },
                        "waits": None if hidden else list(app.waits),
                    }
                    start = time.monotonic()
                    worker.stdin.write(json.dumps(inputs) + "\n")
                    worker.stdin.flush()
                    result = json.loads(worker.stdout.readline(32768))
                    data = {
                        "inputs": inputs,
                        "results": result,
                        "elapsed_ms": (time.time_ns() - switch) / MS,
                        "compute_ms": (time.monotonic() - start) * 1000,
                        "spans": total,
                    }
                    name = f"cut-{n:03}"
                    write_private(a.directory / name, signed(a.id, a.key, data))
                    items[name] = fingerprint(a.directory / name)
            finally:
                worker.terminate()
    except BaseException as exc:
        a.write("failure", {"reason": type(exc).__name__, "items": items})
        raise
    finally:
        done.set()
        watcher.join()
    if stop.is_set():
        raise RuntimeError("resource monitor")
    a.write(
        "receipt",
        {
            "items": items,
            "plan": fingerprint(a.directory / "plan"),
            "seconds": time.monotonic() - began,
            "resources": stats,
        },
    )


def review(split, *, first=False):
    root = ROOT / split
    (folder,) = [p.parent for p in root.glob("*/receipt")]
    a = Archive.open(root, UUID(folder.name))
    plan = a.read("plan")
    receipt = a.read("receipt")
    if (
        plan["split"] != split
        or fingerprint(folder / "plan") != receipt["plan"]
        or len(plan["cases"]) != len(receipt["items"])
    ):
        raise ValueError("inconsistent plan")
    pairs: list[list[dict]] = [[], []]
    spans = 0
    for i, spec in enumerate(plan["cases"]):
        name = f"cut-{i:03}"
        if fingerprint(folder / name) != receipt["items"][name]:
            raise ValueError("receipt mismatch")
        item = verified(a.id, a.key, read_private(folder / name))
        if list(assess(**item["inputs"])) != item["results"]:
            raise ValueError("replay mismatch")
        spans += item["spans"]
        for group, result in zip(pairs, item["results"], strict=True):
            group.append(judge(spec, {**item, "result": result}, False))
    before, after = pairs
    m = metrics(after)
    summary: dict = {
        "before": metrics(before),
        "after": m,
        "spans": spans,
        "seconds": receipt["seconds"],
        "families": {
            f: [sum(r["family"] == f and r["hit"] for r in group) for group in pairs]
            for f in FAMILIES
        },
        "graphs": {
            g: [sum(r["graph"] == g and r["hit"] for r in group) for group in pairs]
            for g in GRAPHS
        },
        "median_ms": {
            k: median(r[k] for r in after) for k in ("elapsed_ms", "compute_ms")
        },
    }
    if split == "sealed":
        gates = {
            k: bool(m[k][1]) and m[k][0] >= 0.9 * m[k][1]
            for k in (
                "detect_precision",
                "detect_recall",
                "eligible_lead",
                "coverage",
                "release_precision",
                "isolated_recall",
            )
        }
        gates.update(
            holds=m["holds"][0] == m["holds"][1],
            false_release=m["false_release"][0] == 0,
            risk=m["risk"][0] <= 0.05 * m["risk"][1],
            replay=len(after) == 110,
        )
        summary["gates"] = gates
    if not first:
        if a.read("scores") != summary:
            raise ValueError("score mismatch")
    else:
        a.write("scores", summary)
    return summary


if __name__ == "__main__":
    os.umask(0o077)
    mode, split = sys.argv[1:]
    if (
        split not in ("development", "validation", "sealed")
        or mode not in ("capture", "verify")
        or os.geteuid() == 0
    ):
        raise ValueError("choose mode and split as ordinary user")
    if mode == "capture":
        capture(split)
    report = review(split, first=mode == "capture")
    print(json.dumps(report))
    if not all(report.get("gates", {}).values()):
        raise SystemExit("research gates failed")
