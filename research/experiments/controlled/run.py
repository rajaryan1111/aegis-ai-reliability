"""Private orchestration only. The diagnostic reader never receives the controller plan."""

import hashlib
import os
import resource
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from aegis.live.archive import Archive
from aegis.live.diagnosis import investigate
from aegis.live.ledger import SERVICES, Ledger, load_snapshot, save_snapshot
from aegis.live.measures import COUNT, MS, chart
from aegis.live.viewer import Viewer
from aegis.live.workload import Workload
from aegis.partitions import canonical

CONDITIONS = (
    "release",
    "coincidence",
    "delayed",
    "healthy",
    "downstream",
    "cascade",
    "single",
    "gradual",
    "missing",
    "noisy",
    "ambiguous",
    "unmarked",
)
MIB = 1 << 20


def digest(data) -> str:
    return hashlib.sha256(canonical(data)).hexdigest()


def size(directory):
    return sum(p.stat().st_size for p in directory.rglob("*") if p.is_file())


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


def swap() -> str:
    if sys.platform == "darwin":
        return subprocess.check_output(
            ["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True, timeout=3
        ).strip()
    return "unavailable"


@dataclass
class Budget:
    directory: Path
    started: float = field(default_factory=time.monotonic)
    cpu: float = field(default_factory=time.process_time)
    initial_swap: str = field(default_factory=swap)
    pressure: int = 0

    def check(self, *, boundary: bool = False):
        if (
            time.monotonic() - self.started > 180
            or peak() > 512 * MIB
            or shutil.disk_usage(self.directory).free < 10240 * MIB
            or size(self.directory) > 32 * MIB
        ):
            raise RuntimeError("workload budget exceeded")
        if boundary and sys.platform == "darwin":
            output = subprocess.check_output(
                ["/usr/bin/memory_pressure", "-Q"], text=True, timeout=3
            )
            free = int(output.strip().rsplit(" ", 1)[-1].rstrip("%"))
            self.pressure = self.pressure + 1 if free < 10 else 0
            if self.pressure >= 2:
                raise RuntimeError("memory pressure")

    def report(self) -> dict:
        return {
            "cpu_s": time.process_time() - self.cpu,
            "wall_s": time.monotonic() - self.started,
            "peak_bytes": peak(),
            "free_bytes": shutil.disk_usage(self.directory).free,
            "swap_before": self.initial_swap,
            "swap_after": swap(),
            "load": os.getloadavg(),
        }


def _request(app: Workload, name: str, i: int):
    if i < 0:
        return app.request("v1")
    new = i % 4 in (1, 2)
    slow = new and name in ("release", "delayed", "ambiguous", "unmarked")
    noise = name == "noisy" and i in (3, 10)
    inventory = {
        "gradual": 6 * (i + 1),
        "downstream": 65,
        "cascade": 65,
        "ambiguous": 60,
    }.get(name, 0)
    return app.request(
        "v2" if new else "v1",
        checkout_ms=80 if slow or noise else 0,
        inventory_ms=inventory,
        gateway_ms=60 if name == "single" else 0,
        inventory_error=name in ("coincidence", "cascade", "missing"),
    )


def _case(name: str, budget: Budget):
    ledger, held = Ledger(), []
    boundary = first = 0
    with Workload() as app:
        for i in range(-COUNT, COUNT):
            budget.check()
            start = time.monotonic()
            if i == 0:
                boundary = time.time_ns()
                if name != "unmarked":
                    ledger.deploy(boundary)
            for row in _request(app, name, i):
                if (
                    i >= 0
                    and row.service == "inventory"
                    and name in ("missing", "delayed")
                ):
                    held.append(row)
                else:
                    ledger.add(row)
            if i == -COUNT:
                first = time.monotonic() - budget.started
            time.sleep(max(0, 0.025 - (time.monotonic() - start)))
        counts = app.totals()
        if counts != {s: 2 * COUNT for s in SERVICES}:
            raise RuntimeError("metric reconciliation failed")
    return ledger, boundary, held, first, counts


def replay(archive: Archive) -> list[dict]:
    receipt = archive.read("receipt")
    packets = []
    for item in receipt["items"]:
        cut = load_snapshot(
            archive.directory, archive.id, archive.key, item["snapshot"]
        )
        packet = investigate(cut, item["case"], item["version"])
        if digest(packet) != item["decision"]:
            raise ValueError("decision replay mismatch")
        packets.append(packet)
    return packets


def collect(
    archive: Archive, order: list[str], viewer: Viewer | None = None
) -> list[dict]:
    if not order or len(set(order)) != len(order) or not set(order) <= set(CONDITIONS):
        raise ValueError("unknown or repeated case")
    budget = Budget(archive.directory)
    items, packets = [], []
    plan = {"order": order, "protocol": "controlled/1"}
    archive.write("plan", plan)
    first_signal = 0
    try:
        for case, name in enumerate(order, 1):
            budget.check(boundary=True)
            book, change, held, first, counts = _case(name, budget)
            first_signal = first_signal or first
            for version in range(1, 3 if name == "delayed" else 2):
                if version == 2:
                    time.sleep(0.1)
                    for row in reversed(held):
                        book.add(row)
                cut = book.snapshot(change, time.time_ns())
                snapshot = save_snapshot(
                    archive.directory, archive.id, archive.key, cut
                )
                # Reopen authenticated bytes before a single diagnostic read.
                verified = load_snapshot(
                    archive.directory, archive.id, archive.key, snapshot
                )
                started = time.perf_counter_ns()
                packet = investigate(verified, case, version)
                decision_ns = time.time_ns()
                duration = (time.perf_counter_ns() - started) / MS
                items.append(
                    {
                        "snapshot": snapshot,
                        "case": case,
                        "version": version,
                        "decision": digest(packet),
                        "compute_ms": duration,
                        "decision_ns": decision_ns,
                        "counts": counts,
                        "chart": chart(verified),
                    }
                )
                packets.append(packet)
                if viewer:
                    viewer.update("collecting", packets)
        budget.check(boundary=True)
        archive.write(
            "receipt",
            {
                "plan_digest": digest(plan),
                "items": items,
                "first_signal_s": first_signal,
                "resource": budget.report(),
            },
        )
        if packets != replay(archive):
            raise RuntimeError("replay diverged")
        if viewer:
            viewer.update("recorded", packets)
        return packets
    except BaseException as exc:
        archive.write("failure", {"reason": type(exc).__name__, "completed": items})
        if viewer:
            viewer.update("interrupted", packets)
        raise
