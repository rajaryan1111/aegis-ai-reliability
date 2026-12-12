"""RS2 offline adjudication. This module does not participate in collection."""

import json
import sys
from datetime import datetime
from pathlib import Path
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import load_snapshot, read_private, signed, verified
from aegis.live.measures import chart
from aegis.live.session import digest, restore
from research.experiments.responders import dry_run

EXPECTED = {
    "healthy": "healthy",
    "noise": "healthy",
    "shift": "healthy",
    "release": "release",
    "shared": "dependency",
    "cascade": "dependency",
    "gradual": "dependency",
    "missing": "abstain",
    "delayed": "abstain",
    "incomplete": "abstain",
    "outage": "abstain",
    "competing": "abstain",
}


def score(a: Archive):
    packets = restore(a)
    plan, stats = a.read("plan"), a.read("scores")
    order = plan["order"]
    if digest(plan) != stats["plan_digest"] or sorted(order) != sorted(EXPECTED):
        raise ValueError("invalid plan")
    expected = [
        (i, v)
        for i, n in enumerate(order, 1)
        for v in range(1, 3 if n == "delayed" else 2)
    ]
    if [(p["case"], p["version"]) for p in packets] != expected:
        raise ValueError("missing cut")
    rows, tasks, key, traces = [], [], {}, set()
    for seq, (p, t) in enumerate(zip(packets, stats["timings"], strict=True), 1):
        name = order[p["case"] - 1]
        data = verified(a.id, a.key, read_private(a.directory / f"input-{seq:02d}"))
        cut = load_snapshot(a.directory, a.id, a.key, data["snapshot"])
        target = "release" if p["version"] == 2 else EXPECTED[name]
        leader = chart(cut)
        traces.update(e.observation.trace for e in cut.rows)
        if name in ("release", "shared", "missing"):
            tasks.append({**p, "chart": leader})
            key[p["id"]] = target
        onset = (
            (datetime.fromisoformat(p["onset"]).timestamp() - cut.boundary / 1e9) * 1000
            if p["onset"]
            else None
        )
        refs = {e["ref"] for e in p["evidence"]}
        cited = all(
            r["refs"] and refs.issuperset(r["refs"]) for r in p["answers"].values()
        )
        rows.append(
            {
                "case": name,
                "version": p["version"],
                "expected": target,
                "outcome": p["outcome"],
                "lead": p["lead"],
                "baseline": leader,
                "received": p["received"],
                "onset_ms": onset,
                "affected": [s["service"] for s in p["services"] if s["affected"]],
                "cited": cited,
                "sources": [s["status"] for s in p["sources"]],
                **t,
            }
        )
    result = {"rows": rows, "traces": len(traces)}
    write_private(a.directory / "judgments", signed(a.id, a.key, result))
    print(json.dumps(result), flush=True)
    print(json.dumps(dry_run(tasks, key, a.directory / "rehearsal")), flush=True)
    if not all(r["outcome"] == r["expected"] and r["cited"] for r in rows):
        raise SystemExit("Negative outcomes preserved")


if __name__ == "__main__":
    score(Archive.open(Path(sys.argv[1]), UUID(sys.argv[2])))
