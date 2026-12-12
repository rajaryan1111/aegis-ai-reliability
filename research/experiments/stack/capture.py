"""RS2 single-use controller. Only recorded inputs and cutoffs reach the workspace."""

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
from research.experiments.stack.monitor import Monitor, gauges
from research.experiments.stack.sustain import resources, wait_up

PLAN = (
    "healthy",
    "release",
    "shared",
    "cascade",
    "gradual",
    "missing",
    "delayed",
    "incomplete",
    "outage",
    "competing",
    "noise",
    "shift",
)
APP_SHA = "72db97249b653cae5a9fb28108a404c1d8e9347f"


def traffic(name):
    ledger, held, current = Ledger(), [], []
    switch = 0
    with Workload() as app:
        for i in range(-16, 16):
            after = i >= 0
            revised = after and i % 4 in (0, 3)
            if i == 0:
                switch = time.time_ns()
                if name != "incomplete":
                    ledger.deploy(switch)
            slow = revised and name in (
                "release",
                "missing",
                "delayed",
                "incomplete",
                "outage",
                "competing",
            )
            inventory = 38 if name == "shift" else 0
            if after:
                if name == "gradual":
                    inventory = 8 + 5 * i
                if name in ("cascade", "competing"):
                    inventory = 48
            rows = app.request(
                "v2" if revised else "v1",
                checkout_ms=88
                if slow
                else 57
                if name == "noise" and i in (3, 10)
                else 0,
                inventory_ms=inventory,
                inventory_error=after and name in ("shared", "cascade"),
            )
            for row in rows:
                if after:
                    current.append(row)
                if (
                    after
                    and row.service == "inventory"
                    and name in ("missing", "delayed")
                ):
                    held.append(row)
                else:
                    ledger.add(row)
            time.sleep(0.012)
        if app.totals() != {s: 32 for s in SERVICES}:
            raise RuntimeError("OTel count mismatch")
    return ledger, held, current, switch


def journal(cut):
    events = []
    if cut.deployment:
        events.append(
            {
                "service": "checkout",
                "revision": "v2",
                "time_s": cut.deployment[0] / 1e9,
                "environment": "owned-loopback",
                "state": "success",
                "sha": APP_SHA,
            }
        )
    return {
        "deployments": events,
        "arrival_ns": cut.deployment[1] if events else cut.cutoff,
        "digest": digest(events),
        "status": "ok" if events else "missing",
        "message": "Checkout v2 enabled in the owned process."
        if events
        else "Missing local switch record.",
    }


def capture(m: Monitor, a: Archive, stop: Event):
    order: list[str] = list(PLAN)
    secrets.SystemRandom().shuffle(order)
    return collect(m, a, stop, order, "official-prometheus/v1")


def collect(m: Monitor, a: Archive, stop: Event, order: list[str], profile: str):
    plan = {"order": order, "profile": profile, "app": APP_SHA}
    a.write("plan", plan)
    session = Session(a, digest([plan["profile"], str(a.id)]))
    metrics = []
    wait_up(m)
    for case, name in enumerate(order, 1):
        if stop.is_set():
            raise RuntimeError("budget")
        m.body = b""
        # The previous cutoff has already observed a whole scrape interval.
        ledger, held, current, switch = traffic(name)
        start = int(switch // 10**9)
        m.body = gauges(current, case * 32)
        if name == "outage":
            m.stop()
        else:
            # One complete scrape and a subsequent whole-second evaluation.
            target = int(time.time() + 0.75) + 1
            time.sleep(max(0, target - time.time() + 0.06))
        end = int(time.time())
        if end <= start:
            time.sleep(max(0, start + 1.03 - time.time()))
            end = int(time.time())
        sources = fetch(m.config, start, end)
        del sources["github"]
        for version in range(1, 3 if name == "delayed" else 2):
            if version == 2:
                time.sleep(0.25)
                for row in reversed(held):
                    ledger.add(row)
            cut = ledger.snapshot(switch, time.time_ns())
            begin = time.monotonic()
            session.append(
                {**sources, "rollout": journal(cut)},
                start,
                end,
                cut.cutoff,
                case,
                version,
                cut,
            )
            metrics.append(
                {
                    "compute_ms": (time.monotonic() - begin) * 1000,
                    "elapsed_ms": (time.time_ns() - switch) / 1e6,
                }
            )
        print("captured", case, flush=True)
        if name == "outage":
            m.body = b""
            m.start()
            wait_up(m)
    session.seal()
    return {"plan_digest": digest(plan), "timings": metrics}


def run(binary: Path, scratch: Path, root: Path):
    if os.geteuid() == 0 or sys.platform != "darwin":
        raise SystemExit("Unprivileged macOS account required")
    os.umask(0o077)
    scratch.mkdir(mode=0o700)
    a = Archive.create(root)
    print("Archive", a.id, flush=True)
    stats = []
    stop, done = Event(), Event()
    thread = Thread(target=resources, args=(done, stop, scratch, stats))
    thread.start()
    try:
        with Monitor(binary, scratch / "monitor").running() as m:
            data = capture(m, a, stop)
        if stop.is_set():
            raise RuntimeError("resource stop")
        a.write("scores", {**data, "resources": stats})
    except BaseException as exc:
        a.write("failure", {"reason": type(exc).__name__, "resources": stats})
        raise
    finally:
        done.set()
        thread.join()


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
