"""Offline adjudication only after the signed run and every batch are complete."""

import json
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import load_snapshot, read_private, signed, verified
from aegis.live.session import digest, restore
from research.experiments.diagnostics.capture import BASE, FAMILIES
from research.experiments.diagnostics.compare import assess, calibration, interval

EXPECTED = {
    "release": ("release", "checkout"),
    "restart": ("release", "checkout"),
    "shifted-release": ("release", "checkout"),
    "shared": ("dependency", "inventory"),
    "cascade": ("dependency", "inventory"),
    "gradual": ("dependency", "inventory"),
    "local": ("service", "gateway"),
    **{n: ("abstain", None) for n in ("dual", "missing", "delayed", "confounded")},
    **{n: ("healthy", None) for n in ("quiet", "noise", "drift", "shifted")},
}
EXPOSED = {"release", "restart", "shifted-release", "dual", "missing", "delayed"}


def unpack(a):
    packets = restore(a)
    schedule = a.read("plan")["schedule"]
    stats = a.read("scores")
    if digest(schedule) != stats["plan_digest"] or sorted(
        x["family"] for x in schedule
    ) != sorted(FAMILIES):
        raise ValueError("schedule mismatch")
    expected = [
        (i, v)
        for i, x in enumerate(schedule, 1)
        for v in range(1, 3 if x["family"] == "delayed" else 2)
    ]
    if [(p["case"], p["version"]) for p in packets] != expected:
        raise ValueError("cut mismatch")
    for seq, (p, t) in enumerate(zip(packets, stats["timings"], strict=True), 1):
        src = verified(a.id, a.key, read_private(a.directory / f"input-{seq:02d}"))
        cut = load_snapshot(a.directory, a.id, a.key, src["snapshot"])
        ranks = assess(cut)
        name = schedule[p["case"] - 1]["family"]
        target, lead = EXPECTED[name] if p["version"] == 1 else EXPECTED["release"]
        refs = {x["ref"] for x in p["evidence"]}
        citations = [x["refs"] for x in p["answers"].values()] + [p["next_refs"]]
        onset = (
            (datetime.fromisoformat(p["onset"]).timestamp() - cut.boundary / 1e9) * 1000
            if p["onset"]
            else None
        )
        yield {
            "family": name,
            "target": target,
            "lead": lead,
            "version": p["version"],
            "outcome": p["outcome"],
            "actual": p["lead"],
            "correct": (p["outcome"], p["lead"]) == (target, lead),
            "detected": any(s["affected"] for s in p["services"]),
            "cited": all(r and refs.issuperset(r) for r in citations),
            "monitor": p["sources"][0]["status"],
            "onset_ms": onset,
            "edges": len(p["edges"]),
            "received": p["received"],
            **ranks,
            **t,
        }


def rate(rows, fn):
    k = sum(bool(fn(r)) for r in rows)
    return [k, len(rows), interval(k, len(rows))]


def summarize(all_rows):
    rows = [r for r in all_rows if r["version"] == 1]
    eligible = [r for r in rows if r["lead"]]
    pos = [r for r in eligible if r["target"] == "release"]
    incidents = [r for r in rows if r["target"] != "healthy"]
    issued = [r for r in rows if r["actual"]]
    holds = [r for r in rows if r["target"] == "abstain"]

    def release(r):
        return r["outcome"] == "release"

    results = {
        "decisions": rate(rows, lambda r: r["correct"]),
        "detection_recall": rate(incidents, lambda r: r["detected"]),
        "detection_precision": rate(
            [r for r in rows if r["detected"]], lambda r: r["target"] != "healthy"
        ),
        "eligible_coverage": rate(eligible, lambda r: r["actual"]),
        "incident_coverage": rate(incidents, lambda r: r["actual"]),
        "top1": rate(eligible, lambda r: r["actual"] == r["lead"]),
        "selective_risk": rate(issued, lambda r: not r["correct"]),
        "precision": rate(
            [r for r in rows if release(r)], lambda r: r["target"] == "release"
        ),
        "recall": rate(pos, release),
        "all_interventions": rate([r for r in rows if r["family"] in EXPOSED], release),
        "false_release": rate([r for r in rows if r["target"] != "release"], release),
        "coincidental": rate([r for r in rows if r["family"] not in EXPOSED], release),
        "holds": rate(holds, lambda r: r["outcome"] == "abstain"),
        "wrong_holds": rate(eligible, lambda r: r["outcome"] == "abstain"),
        "later": rate(
            [r for r in all_rows if r["version"] == 2], lambda r: r["correct"]
        ),
        "restart": rate(
            [r for r in rows if r["family"] == "restart"],
            lambda r: r["correct"] and r["monitor"] == "ok",
        ),
        "citations": rate(all_rows, lambda r: r["cited"]),
        "dual_top2": rate(
            [r for r in rows if r["family"] == "dual"],
            lambda r: set(r.get("exclusive", [])[:2]) == {"checkout", "inventory"},
        ),
        "offset": rate(
            [r for r in rows if r["family"].startswith("shifted")],
            lambda r: r.get("offset"),
        ),
        "drift": rate(
            [r for r in rows if r["family"] == "drift"], lambda r: r.get("broad")
        ),
        "false_shift_flags": rate(
            [
                r
                for r in rows
                if not r["family"].startswith("shifted")
                and r["family"] != "drift"
                and "offset" in r
            ],
            lambda r: r["offset"] or r["broad"],
        ),
    }
    ranks = {}
    for method in ("p2", "temporal", "exclusive"):
        positions = [
            r[method].index(r["lead"]) + 1 if method in r else 0 for r in eligible
        ]
        ranks[method] = {
            "top1": rate(positions, lambda i: i == 1),
            "top2": rate(positions, lambda i: 0 < i <= 2),
            "mrr": mean(1 / i if i else 0 for i in positions),
        }
    pairs = [
        (r["vote"], r["exclusive"][0] == r["lead"]) for r in eligible if "vote" in r
    ]
    passed = all(
        results[k][1] and results[k][0] >= 0.9 * results[k][1]
        for k in (
            "detection_recall",
            "detection_precision",
            "eligible_coverage",
            "top1",
            "precision",
            "recall",
        )
    )
    passed = (
        passed
        and all(results[k][0] == 0 for k in ("false_release", "selective_risk"))
        and all(
            results[k][0] == results[k][1]
            for k in ("holds", "later", "restart", "citations")
        )
    )
    return {
        "metrics": results,
        "ranks": ranks,
        "calibration": calibration(pairs) if pairs else None,
        "median_ms": {
            k: median(r[k] for r in incidents if r[k] is not None)
            for k in ("elapsed_ms", "compute_ms", "onset_ms")
            if any(r[k] is not None for r in incidents)
        },
        "families": {
            n: rate([r for r in rows if r["family"] == n], lambda r: r["correct"])
            for n in FAMILIES
        },
        "passed": bool(passed),
    }


def score(root):
    records = [
        p
        for p in root.glob("*/plan")
        if (p.parent / "scores").exists() and not (p.parent / "receipt").exists()
    ]
    (index,) = records
    a = Archive.open(root, UUID(index.parent.name))
    plan = a.read("plan")
    stats = a.read("scores")
    ids = plan["batches"]
    if (
        plan["app"] != BASE
        or len(ids) != (4 if plan["split"] == "sealed" else 1)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("invalid run")
    rows = [r for uid in ids for r in unpack(Archive.open(root, UUID(uid)))]
    answer = summarize(rows)
    write_private(
        a.directory / "judgments",
        signed(a.id, a.key, {"rows": rows, "summary": answer}),
    )
    print(json.dumps({"results": answer, "rows": rows, "stats": stats}))
    if not answer["passed"]:
        raise SystemExit("Negative outcomes preserved")


if __name__ == "__main__":
    score(Path(sys.argv[1]))
