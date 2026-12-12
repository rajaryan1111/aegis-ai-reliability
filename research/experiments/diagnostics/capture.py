"""One owner-run capture per split. Keep interventions outside the diagnostic inputs."""

import os
import secrets
import sys
import time
from pathlib import Path
from threading import Event, Thread

from aegis.live.archive import Archive
from aegis.live.ledger import SERVICES, Ledger
from aegis.live.session import Session, digest
from aegis.live.sources import fetch
from aegis.live.workload import Workload
from research.experiments.stack.capture import journal
from research.experiments.stack.demo import PROM, check
from research.experiments.stack.monitor import Monitor, gauges
from research.experiments.stack.sustain import resources, wait_up

BASE = "4e81ddf45e9e8ba0f48bf8a143fcc3d2ba4c8c97"
FAMILIES = (
    "release",
    "restart",
    "shifted-release",
    "shared",
    "cascade",
    "gradual",
    "local",
    "dual",
    "missing",
    "delayed",
    "confounded",
    "quiet",
    "noise",
    "drift",
    "shifted",
)


def plan(validation):
    rng = secrets.SystemRandom()
    order = list(FAMILIES)
    rng.shuffle(order)

    def draw(a, b):
        return a - 1 if validation else rng.randint(a, b)

    return [
        {
            "family": name,
            "v2": sorted(
                j + i for i in range(0, 16, 4) for j in rng.sample(range(4), 2)
            ),
            "wait": draw(70, 100) + {"restart": 2, "shifted-release": 4}.get(name, 0),
            "shared": draw(36, 54),
            "slope": draw(4, 6),
            "drift": draw(3, 6),
            "offset": draw(28, 34),
        }
        for name in order
    ]


def traffic(run):
    name = run["family"]
    ledger, held, current = Ledger(), [], []
    switch = 0
    with Workload() as app:
        for i in range(-16, 16):
            revised = i in run["v2"]
            if i == 0:
                switch = time.time_ns()
                ledger.deploy(switch)
            inventory = run["offset"] if name in ("shifted", "shifted-release") else 0
            checkout = gateway = 0
            if i >= 0:
                if revised and name in (
                    "release",
                    "restart",
                    "shifted-release",
                    "dual",
                    "missing",
                    "delayed",
                ):
                    checkout = run["wait"]
                if name in ("shared", "cascade", "dual"):
                    inventory = run["shared"]
                elif name == "confounded" and revised:
                    inventory = run["wait"]
                elif name == "gradual":
                    inventory = 8 + i * run["slope"]
                elif name == "local":
                    gateway = run["shared"] + 2
                elif name == "drift":
                    gateway = checkout = inventory = run["drift"]
                elif name == "noise" and i in (2, 13):
                    gateway = run["wait"]
            rows = app.request(
                "v2" if revised else "v1",
                checkout_ms=checkout,
                inventory_ms=inventory,
                gateway_ms=gateway,
                inventory_error=i >= 0 and name == "cascade",
            )
            for row in rows:
                if i >= 0:
                    current.append(row)
                if (
                    i >= 0
                    and name in ("missing", "delayed")
                    and row.service == "inventory"
                ):
                    held.append(row)
                else:
                    ledger.add(row)
        if app.totals() != {s: 32 for s in SERVICES}:
            raise RuntimeError("request loss")
    return ledger, held, current, switch


def batch(m, a, schedule, deadline, stop):
    session = Session(a, digest([BASE, str(a.id)]))
    timings = []
    for case, run in enumerate(schedule, 1):
        if stop.is_set() or time.monotonic() > deadline:
            raise RuntimeError("budget")
        m.body = b""
        restart = None
        if run["family"] == "restart":
            m.stop()
            t = time.monotonic()
            m.start()
            wait_up(m)
            restart = time.monotonic() - t
        ledger, held, current, switch = traffic(run)
        if run["family"] == "delayed":
            time.sleep(0.7)
        m.body = gauges(current, case * 32)
        target = int(time.time() + 0.80) + 1
        time.sleep(max(0, target + 0.07 - time.time()))
        start, end = switch // 10**9, int(time.time())
        sources = fetch(m.config, start, end)
        del sources["github"]
        for version in range(1, 3 if run["family"] == "delayed" else 2):
            if version == 2:
                time.sleep(0.2)
                for o in reversed(held):
                    ledger.add(o)
            cut = ledger.snapshot(switch, time.time_ns())
            rollout = journal(cut)
            rollout["deployments"][0]["sha"] = BASE
            rollout["digest"] = digest(rollout["deployments"])
            begin = time.monotonic()
            session.append(
                {**sources, "rollout": rollout},
                start,
                end,
                cut.cutoff,
                case,
                version,
                cut,
            )
            timings.append(
                {
                    "restart_s": restart,
                    "compute_ms": (time.monotonic() - begin) * 1000,
                    "elapsed_ms": (time.time_ns() - switch) / 1e6,
                }
            )
        print("window", case, flush=True)
    session.seal()
    a.write("scores", {"timings": timings, "plan_digest": digest(schedule)})


def capture(binary, scratch, root, split):
    if (
        split not in ("validation", "sealed")
        or os.geteuid() == 0
        or sys.platform != "darwin"
    ):
        raise ValueError("unprivileged Darwin and named split required")
    check(binary, PROM)
    os.umask(0o077)
    scratch.mkdir(mode=0o700)
    root.mkdir(mode=0o700, parents=True)
    record = Archive.create(root)
    schedules = [
        plan(split == "validation") for _ in range(1 if split == "validation" else 4)
    ]
    batches = [Archive.create(root) for _ in schedules]
    record.write(
        "plan", {"split": split, "app": BASE, "batches": [str(a.id) for a in batches]}
    )
    for a, schedule in zip(batches, schedules, strict=True):
        a.write("plan", {"schedule": schedule})
    stats = []
    done, stop = Event(), Event()
    deadline = time.monotonic() + 900
    thread = Thread(target=resources, args=(done, stop, scratch, stats))
    thread.start()
    try:
        with Monitor(binary, scratch / "monitor").running() as m:
            wait_up(m)
            for a, schedule in zip(batches, schedules, strict=True):
                batch(m, a, schedule, deadline, stop)
        if stop.is_set():
            raise RuntimeError("resource stop")
    except BaseException as exc:
        record.write("failure", {"error": type(exc).__name__, "resources": stats})
        raise
    finally:
        done.set()
        thread.join()
    record.write(
        "scores", {"resources": stats, "duration": 900 + time.monotonic() - deadline}
    )
    print("complete", flush=True)


if __name__ == "__main__":
    capture(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
