"""Fresh owned workload. Scenario truth is available only to the controller and evaluator."""

import time
from collections.abc import Sequence
from threading import Event

from aegis.live.archive import Archive
from aegis.live.ledger import SERVICES, Ledger
from aegis.live.measures import COUNT
from aegis.live.session import Session, digest
from aegis.live.viewer import Viewer
from aegis.live.workload import Workload
from research.experiments.controlled.run import Budget
from research.experiments.integration.peer import pull

CONDITIONS = (
    "release",
    "shared",
    "missing",
    "healthy",
    "cascade",
    "delayed",
    "noisy",
    "incorrect",
    "incomplete",
    "outage",
    "stale",
)


def _measure(name: str, budget: Budget):
    book, held = Ledger(), []
    change = 0
    with Workload() as workload:
        for i in range(-COUNT, COUNT):
            budget.check()
            start = time.monotonic()
            if i == 0:
                change = time.time_ns()
                book.deploy(change)
            after = i >= 0
            v2 = after and i % 4 in (1, 2)
            slow = v2 and name in (
                "release",
                "missing",
                "incorrect",
                "incomplete",
                "outage",
                "stale",
                "delayed",
            )
            rows = workload.request(
                "v2" if v2 else "v1",
                checkout_ms=73
                if slow
                else 51
                if name == "noisy" and i in (5, 8)
                else 0,
                inventory_ms=54 if after and name == "cascade" else 0,
                inventory_error=after and name in ("shared", "cascade"),
            )
            for row in rows:
                if (
                    after
                    and name in ("delayed", "missing")
                    and row.service == "inventory"
                ):
                    held.append(row)
                else:
                    book.add(row)
            time.sleep(max(0, 0.02 - (time.monotonic() - start)))
        if workload.totals() != {s: COUNT * 2 for s in SERVICES}:
            raise RuntimeError("missing SDK counts")
    return book, change, held


def collect(
    archive: Archive,
    order: Sequence[str] = CONDITIONS,
    viewer: Viewer | None = None,
    stop: Event | None = None,
) -> list[dict]:
    if not order or len(set(order)) != len(order) or not set(order) <= set(CONDITIONS):
        raise ValueError("invalid workload plan")
    budget = Budget(archive.directory)
    session = Session(archive, "owned-lab/v1")
    plan = {"order": list(order), "version": "integration/v1"}
    archive.write("plan", plan)
    try:
        for case, name in enumerate(order, 1):
            if stop and stop.is_set():
                raise RuntimeError("system budget")
            budget.check(boundary=True)
            book, change, held = _measure(name, budget)
            for version in range(1, 3 if name == "delayed" else 2):
                if version == 2:
                    for row in reversed(held):
                        book.add(row)
                response, start, end = pull(
                    book.snapshot(change, time.time_ns()), name, archive.directory
                )
                cutoff = time.time_ns()
                session.append(
                    response,
                    start,
                    end,
                    cutoff,
                    case,
                    version,
                    book.snapshot(change, cutoff),
                )
                if viewer:
                    viewer.update("collecting", session.packets)
        budget.check(boundary=True)
        session.seal()
        archive.write(
            "scores", {"plan_digest": digest(plan), "resources": budget.report()}
        )
        if viewer:
            viewer.update("recorded", session.packets)
        return session.packets
    except BaseException as exc:
        archive.write(
            "failure", {"reason": type(exc).__name__, "completed": len(session.packets)}
        )
        if viewer:
            viewer.update("interrupted", session.packets)
        raise
