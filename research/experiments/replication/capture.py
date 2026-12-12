"""Controller-only interventions. Send anonymous observed prefixes to a separate interpreter."""

import json
import os
import secrets
import subprocess
import sys
import time
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from threading import Event, Thread

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import signed
from research.experiments.replication.orders import Orders
from research.experiments.stack.demo import PROM, check
from research.experiments.stack.monitor import Monitor
from research.experiments.stack.sustain import resources, wait_up

GRAPHS = ("chain", "fan", "diamond", "parallel", "queue")
FAMILIES = (
    "release",
    "dependency",
    "coincident",
    "dual",
    "partial",
    "missing",
    "delayed",
    "skew",
    "drift",
    "offset",
    "contention",
    "weak",
    "noisy",
    "healthy",
    "overlap",
)
MS = 10**6


def draw(split):
    rnd = secrets.SystemRandom()
    if split == "sealed":
        cases = [(g, f) for g in GRAPHS for f in FAMILIES] * 2
    else:
        cases = [
            ("chain" if split == "development" else "fan", f)
            for f in ("healthy", "release", "dependency")
        ]
    rnd.shuffle(cases)
    return [
        {
            "graph": g,
            "family": f,
            "penalty": rnd.randint(60, 85),
            "wait": rnd.randint(30, 48),
            "weak": rnd.randint(12, 20),
            "v2": [8 + 2 * j + rnd.randrange(2) for j in range(4)],
        }
        for g, f in cases
    ]


def intervention(spec, i):
    f = spec["family"]
    dst = "cache" if spec["graph"] == "diamond" else "stock"
    delays = {dst: 27} if f == "offset" else {}
    if i >= 8:
        if f in ("release", "offset", "missing", "delayed", "overlap"):
            delays["lookup"] = spec["penalty"]
        if f == "coincident" and i in spec["v2"]:
            delays[dst] = spec["penalty"]
        if f in ("dependency", "partial", "skew", "dual"):
            delays[dst] = spec["wait"]
        if f in ("dual", "overlap"):
            delays["front"] = spec["wait"]
        if f == "contention":
            delays["slot"] = spec["wait"]
        if f == "weak" or (f == "noisy" and i == 13):
            delays["pricing"] = spec["weak"]
    return delays


def collect(app, spec):
    app.route(spec["graph"])
    rows, held = [], []
    origin = time.time_ns()
    switch = 0
    total = 0
    for i in range(16):
        if i == 8:
            switch = time.time_ns()
        revision = "v2" if i in spec["v2"] else "v1"
        for name, span, parent, start, end, rev in app.order(
            revision, intervention(spec, i)
        ):
            total += 1
            f = spec["family"]
            dst = "cache" if spec["graph"] == "diamond" else "stock"
            if i >= 8 and f == "partial" and i % 4 == 0:
                continue
            if i >= 8 and f == "skew" and name == dst:
                start += 100 * MS
                end += 100 * MS
            if i >= 8 and f == "drift":
                end += 2 * MS
            entry = [
                i,
                name,
                span,
                parent,
                (start - origin) / MS,
                (end - origin) / MS,
                rev,
            ]
            if i >= 8 and f in ("missing", "delayed") and name == dst:
                if f == "delayed":
                    held.append(entry)
            else:
                rows.append(entry)
    if spec["family"] in ("skew", "drift"):
        time.sleep(0.11)
    return origin, switch, total, rows, held


def check_scrape(m, count):
    start = time.time()
    m.body = f"replication_spans {count}\n".encode()
    for _ in range(30):
        values = m.read(
            "timestamp(replication_spans) and (replication_spans == " + str(count) + ")"
        )["data"]["result"]
        if len(values) == 1 and start < float(values[0]["value"][1]) <= time.time():
            return (time.time() - start) * 1000
        time.sleep(0.1)
    raise TimeoutError("missing workload scrape")


def run(split, binary, scratch, root):
    if split not in ("development", "validation", "sealed") or os.geteuid() == 0:
        raise ValueError("named split and unprivileged account required")
    os.umask(0o077)
    scratch.mkdir(mode=0o700)
    root.mkdir(mode=0o700, parents=True)
    a = Archive.create(root)
    plan = draw(split)
    a.write("plan", {"split": split, "cases": plan})
    done, stop = Event(), Event()
    stats = []
    sampled = Thread(target=resources, args=(done, stop, scratch, stats))
    sampled.start()
    began = time.monotonic()
    restarts = []
    items = {}
    total = 0
    try:
        with ExitStack() as stack:
            app = stack.enter_context(Orders())
            worker = stack.enter_context(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-I",
                        str(Path(__file__).with_name("infer.py").resolve()),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                    cwd=scratch,
                    env={"PYTHONDONTWRITEBYTECODE": "1"},
                )
            )
            stack.callback(worker.terminate)
            m = None
            if split == "sealed":
                check(binary, PROM)
                m = stack.enter_context(Monitor(binary, scratch / "monitor").running())
                wait_up(m)
            for n, spec in enumerate(plan):
                if time.monotonic() - began > 900 or stop.is_set():
                    raise RuntimeError("budget")
                restart = n in (50, 100) and m is not None
                if m is not None and restart:
                    prior = check_scrape(m, total)
                    t = time.monotonic()
                    m.stop()
                    m.start()
                    wait_up(m)
                    restarts.append({"up_s": time.monotonic() - t, "prior_ms": prior})
                origin, switch, nspans, rows, late = collect(app, spec)
                total += nspans
                for version in range(1, 3 if late else 2):
                    if version == 2:
                        time.sleep(0.075)
                        rows.extend(reversed(late))
                    observed = {
                        "switch": (switch - origin) / MS,
                        "cutoff": (time.time_ns() - origin) / MS,
                        "rows": rows,
                    }
                    if worker.stdin is None or worker.stdout is None:
                        raise RuntimeError("pipe")
                    start = time.monotonic()
                    worker.stdin.write(json.dumps(observed) + "\n")
                    worker.stdin.flush()
                    result = json.loads(worker.stdout.readline())
                    ms = (time.monotonic() - start) * 1000
                    name = f"cut-{n:03d}-{version}"
                    payload = signed(
                        a.id,
                        a.key,
                        {
                            "observed": observed,
                            "result": result,
                            "sequence": name,
                            "spans": nspans,
                            "compute_ms": ms,
                            "elapsed_ms": (time.time_ns() - switch) / MS,
                        },
                    )
                    write_private(a.directory / name, payload)
                    items[name] = sha256(payload).hexdigest()
                if m is not None and restart:
                    restarts[-1]["new_ms"] = check_scrape(m, total)
                if n % 20 == 0:
                    print("captured", n + 1, flush=True)
        if stop.is_set():
            raise RuntimeError("budget")
    except BaseException as exc:
        a.write("failure", {"type": type(exc).__name__, "partial": items})
        raise
    finally:
        done.set()
        sampled.join()
    a.write(
        "receipt",
        {
            "items": items,
            "spans": total,
            "restarts": restarts,
            "resources": stats,
            "seconds": time.monotonic() - began,
            "plan": sha256((a.directory / "plan").read_bytes()).hexdigest(),
        },
    )
    print("signed", len(items), flush=True)


if __name__ == "__main__":
    run(sys.argv[1], *map(Path, sys.argv[2:]))
