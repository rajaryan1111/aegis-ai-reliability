"""Adjudicate sealed, signed observations. Include every designated case."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import read_private, signed, verified
from research.experiments.diagnostics.compare import interval
from research.experiments.replication.capture import FAMILIES, GRAPHS
from research.experiments.replication.infer import decide

CONTROLS = {"healthy", "drift", "noisy"}
EXPOSED = {"release", "offset", "missing", "delayed", "overlap"}
SINGLE = {"release", "offset", "dependency", "coincident", "weak"}


def judge(spec, item, late):
    g, f = spec["graph"], spec["family"]
    dst = "cache" if g == "diamond" else "stock"
    target = (
        "checkout"
        if f in ("release", "offset") or late
        else "pricing"
        if f == "weak"
        else dst
        if f in ("dependency", "coincident")
        else None
    )
    expected = (
        "release"
        if target == "checkout"
        else "service"
        if target
        else "quiet"
        if f in CONTROLS
        else "hold"
    )
    d = item["result"]
    pair = {"front", "checkout" if f == "overlap" else dst}
    return {
        **d,
        "graph": g,
        "family": f,
        "target": target,
        "expected": expected,
        "late": late,
        "hit": d["outcome"] == expected and target == d["lead"],
        "both": set(d["union"][:2]) == pair,
        "both_active": set(d["active"]) == pair,
        "elapsed_ms": item["elapsed_ms"],
        "compute_ms": item["compute_ms"],
    }


def count(rows, key):
    n = len(rows)
    k = sum(bool(key(r)) for r in rows)
    return [k, n, interval(k, n)]


def metrics(rows):
    incidents = [r for r in rows if r["family"] not in CONTROLS]
    eligible = [r for r in rows if r["target"]]
    multi = [r for r in rows if r["family"] in ("dual", "overlap")]
    leads = [r for r in rows if r["lead"]]

    def release(r):
        return r["outcome"] == "release"

    return {
        "disposition": count(rows, lambda r: r["hit"]),
        "detect_precision": count(
            [r for r in rows if r["detected"]], lambda r: r["family"] not in CONTROLS
        ),
        "detect_recall": count(incidents, lambda r: r["detected"]),
        "eligible_lead": count(eligible, lambda r: r["lead"] == r["target"]),
        "coverage": count(eligible, lambda r: r["lead"]),
        "incident_coverage": count(incidents, lambda r: r["lead"]),
        "risk": count(leads, lambda r: not r["hit"]),
        "holds": count(
            [r for r in rows if r["expected"] == "hold"],
            lambda r: r["outcome"] == "hold",
        ),
        "wrong_holds": count(eligible, lambda r: r["outcome"] == "hold"),
        "release_precision": count(
            [r for r in rows if release(r)], lambda r: r["expected"] == "release"
        ),
        "isolated_recall": count(
            [r for r in rows if r["expected"] == "release"], release
        ),
        "all_penalties": count([r for r in rows if r["family"] in EXPOSED], release),
        "false_release": count(
            [r for r in rows if r["family"] not in EXPOSED], release
        ),
        "both": count(multi, lambda r: r["both"]),
        "both_active": count(multi, lambda r: r["both_active"]),
        "complete": count(rows, lambda r: r["complete"]),
        "offset": count(rows, lambda r: r["offset"]),
        "strong_risk": count(
            [r for r in leads if r["tier"] == "strong"], lambda r: not r["hit"]
        ),
        "limited_risk": count(
            [r for r in leads if r["tier"] == "limited"], lambda r: not r["hit"]
        ),
        **{
            method: ranking(eligible, method)
            for method in ("p2", "temporal", "subtraction", "union")
        },
    }


def ranking(rows, method):
    positions = [
        r[method].index(r["target"]) + 1 if r["target"] in r[method] else 0
        for r in rows
    ]
    return {
        "first": count(positions, lambda n: n == 1),
        "two": count(positions, lambda n: 0 < n <= 2),
        "mrr": mean(1 / n if n else 0 for n in positions) if positions else None,
    }


def review(a):
    receipt = a.read("receipt")
    plan = a.read("plan")
    if receipt["plan"] != sha256(read_private(a.directory / "plan")).hexdigest():
        raise ValueError("plan mismatch")
    cases = plan["cases"]
    sealed = plan["split"] == "sealed"
    if sealed and sorted((r["graph"], r["family"]) for r in cases) != sorted(
        [(g, f) for g in GRAPHS for f in FAMILIES] * 2
    ):
        raise ValueError("omitted case")
    rows = []
    late = []
    spans = 0
    for n, spec in enumerate(cases):
        for v in range(1, 3 if spec["family"] == "delayed" else 2):
            name = f"cut-{n:03d}-{v}"
            blob = read_private(a.directory / name)
            if sha256(blob).hexdigest() != receipt["items"][name]:
                raise ValueError("hash mismatch")
            item = verified(a.id, a.key, blob)
            if item["sequence"] != name or item["result"] != decide(item["observed"]):
                raise ValueError("replay mismatch")
            (late if v == 2 else rows).append(judge(spec, item, v == 2))
            if v == 1:
                spans += item["spans"]
    if len(receipt["items"]) != len(rows) + len(late) or spans != receipt["spans"]:
        raise ValueError("coverage mismatch")
    m = metrics(rows)
    gates = {
        k: m[k][1] > 0 and m[k][0] >= 0.9 * m[k][1]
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
        risk=m["risk"][0] <= 0.05 * m["risk"][1],
        false_release=m["false_release"][0] == 0,
        holds=m["holds"][0] == m["holds"][1],
        late=all(r["hit"] for r in late),
        restarts=len(receipt["restarts"]) == (2 if sealed else 0),
    )
    return {
        "metrics": m,
        "gates": gates if sealed else {},
        "late": count(late, lambda r: r["hit"]),
        "graphs": {g: metrics([r for r in rows if r["graph"] == g]) for g in GRAPHS},
        "families": {
            f: metrics([r for r in rows if r["family"] == f]) for f in FAMILIES
        },
        "median_ms": {
            k: median(r[k] for r in rows) for k in ("compute_ms", "elapsed_ms")
        },
        "offered": spans,
        "admitted": sum(r["admitted"] for r in rows),
        "replayed": len(rows) + len(late),
        "rows": rows,
    }


def open_run(root):
    (folder,) = [p.parent for p in root.glob("*/receipt")]
    return Archive.open(root, UUID(folder.name))


if __name__ == "__main__":
    a = open_run(Path(sys.argv[1]))
    result = review(a)
    aggregate = {k: v for k, v in result.items() if k != "rows"}
    blob = signed(a.id, a.key, aggregate)
    if verified(a.id, a.key, blob) != aggregate:
        raise ValueError("judgment verification")
    write_private(a.directory / "judgment", blob)
    print(json.dumps(result))
    if not all(result["gates"].values()):
        raise SystemExit("Failed research gates retained")
