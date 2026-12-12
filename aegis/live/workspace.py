"""Verified projection over one owner's historical prefix. No network or model calls."""

from collections import defaultdict
from dataclasses import replace
from hashlib import sha256

from aegis.live.diagnosis import investigate
from aegis.live.ledger import SERVICES, Snapshot
from aegis.live.measures import MS, groups, latency, utc
from aegis.live.recordings import SECOND, metrics, visible
from aegis.partitions import canonical


def topology(cut: Snapshot) -> list[dict]:
    observations = [
        entry.observation
        for entry in cut.rows
        if entry.arrived_ns <= cut.cutoff
        and cut.boundary <= entry.observation.event_ns < cut.cutoff
    ]
    index = {(s.trace, s.span): s for s in observations}
    edges = defaultdict(list)
    for child in observations:
        parent = index.get((child.trace, child.parent))
        if (
            parent is not None
            and parent.service != child.service
            and parent.event_ns <= child.event_ns
            and parent.event_ns + parent.duration_ns
            >= child.event_ns + child.duration_ns
        ):
            edges[parent.service, child.service].append(
                child.event_ns + child.duration_ns
            )
    return [
        {
            "source": a,
            "target": b,
            "count": len(times),
            "state": "stale" if cut.cutoff - max(times) > 5 * SECOND else "observed",
            "ref": f"E{SERVICES.index(b) + 1}",
        }
        for (a, b), times in sorted(edges.items())
    ]


def _conflicts(inputs: dict, cut: Snapshot) -> list[str]:
    prom = inputs["prometheus"]
    changes = inputs["rollout"] if "rollout" in inputs else inputs["github"]
    reasons = []
    if prom["status"] != "ok":
        reasons.append("Prometheus recordings are " + prom["status"] + ".")
    else:
        _, current = groups(cut)
        reported = {(r["service"], r["revision"]): r for r in prom["rows"]}
        actual = defaultdict(list)
        for samples in current.values():
            for row in samples:
                actual[row.service, row.revision].append(row)
        if (
            len(reported) != len(prom["rows"])
            or reported.keys() != actual.keys()
            or any(
                r["requests"] != len(actual[k])
                or r["errors"] != sum(s.error for s in actual[k])
                or abs(r["latency_ms"] - latency(actual[k])) > 0.01
                for k, r in reported.items()
            )
        ):
            reasons.append(
                "Recording totals or medians disagree with the trace window."
            )
    deployments = changes["deployments"]
    if changes["status"] != "ok" or len(deployments) != 1:
        reasons.append("A single verified deployment status is unavailable.")
    else:
        release = deployments[0]
        if (
            not cut.deployment
            or release["state"] != "success"
            or release["service"] != "checkout"
            or release["revision"] != "v2"
            or int(release["time_s"]) != cut.deployment[0] // SECOND
        ):
            reasons.append(
                "The release status, revision or rollout time conflicts with observed exposure."
            )
    return reasons


def _hold(p: dict, reasons: list[str]):
    p["missing"].extend(reasons)
    p.update(
        outcome="abstain",
        lead=None,
        summary="Source evidence is incomplete or conflicting.",
        confidence="Attribution withheld until the source records agree.",
        next_step="Check the recording interval and deployment status against the observed revisions.",
        next_refs=["P1", "G1", "E6"],
    )
    if p["received"] < p["expected"]:
        p["next_step"] = (
            "Check exporter delivery for missing traces before comparing revisions."
        )
        p["next_refs"] = ["E1", "E3", "P1"]
    if p["severity"] == "None":
        p["severity"] = "Unknown"
    p["candidates"].insert(
        0,
        {
            "name": "Unverified source context",
            "support": reasons[0],
            "against": "Timing alone cannot identify a responsible revision.",
            "refs": ["P1", "G1"],
        },
    )


def _relations(p: dict, history: list[dict]) -> list[dict]:
    symptoms = {s["service"] for s in p["services"] if s["affected"]}
    matches = []
    for older in reversed(history):
        if older["case"] == p["case"] or older["cutoff"] >= p["cutoff"]:
            continue
        common = symptoms & {s["service"] for s in older["services"] if s["affected"]}
        if common:
            matches.append(
                {
                    "id": older["id"],
                    "reason": "Also affected " + ", ".join(sorted(common)) + ".",
                }
            )
    return matches[:3]


def _answers(p: dict) -> dict:
    affected = [s["service"] for s in p["services"] if s["affected"]]
    lead = p["candidates"][0] if p["candidates"] else None
    refs = lead["refs"] if lead else [s["ref"] for s in p["services"]]

    checkout = next(s for s in p["services"] if s["service"] == "checkout")
    comparison = "Checkout latency cannot be compared without both windows."
    if checkout["baseline_ms"] is not None and checkout["latency_ms"] is not None:
        comparison = (
            f"Checkout median was {checkout['baseline_ms']} ms at baseline "
            f"and {checkout['latency_ms']} ms in the comparison window."
        )

    def answer(text, ids):
        return {"text": text, "refs": list(dict.fromkeys(ids))}

    return {
        "why": answer(
            comparison + " " + p["summary"] + " " + p["confidence"],
            refs + ["P1", checkout["ref"]],
        ),
        "deployment": answer(
            "Checkout v2 is a candidate. The evidence does not prove cause."
            if p["outcome"] == "release"
            else "The evidence does not establish the deployment as the cause. "
            + p.get("association", p["summary"]),
            ["G1", "P1", *refs],
        ),
        "affected": answer(
            "Flagged services: " + ", ".join(affected)
            if affected
            else "No threshold crossing is established in the available data.",
            [s["ref"] for s in p["services"]],
        ),
        "against": answer(
            lead["against"] if lead else "No causal hypothesis was released.", refs
        ),
        "missing": answer(
            " ".join(p["missing"])
            or "The required signals for this decision are present.",
            [*refs, "P1", "G1"],
        ),
        "next": answer(p["next_step"], p["next_refs"]),
        "similar": answer(
            " ".join(m["id"] + " " + m["reason"] for m in p["similar"])
            or "No earlier matching symptom in this scoped history.",
            ["H1"],
        ),
    }


def project(
    inputs: dict,
    start: int,
    end: int,
    cutoff: int,
    case: int,
    version: int,
    history: list[dict],
    cut: Snapshot | None = None,
) -> dict:
    # Only the owned, signed trace path can carry a local journal. A configured
    # GitHub failure must never be replaced by an alternate change source.
    local = "rollout" in inputs
    if local and (cut is None or "github" in inputs):
        raise ValueError("incompatible rollout journal")
    change_source, title_text = (
        ("rollout", "Local rollout journal") if local else ("github", "GitHub")
    )
    labels = inputs.get("grafana_labels")
    inputs = visible(inputs, start, end, cutoff)
    if cut is not None:
        if cut.cutoff != cutoff:
            raise ValueError("cutoff mismatch")
        cut = replace(
            cut,
            rows=tuple(
                e
                for e in cut.rows
                if e.arrived_ns <= cutoff and e.observation.event_ns < cutoff
            ),
        )
        p = investigate(cut, case, version)
        if reasons := _conflicts(inputs, cut):
            _hold(p, reasons)
    else:
        p = metrics(inputs, start, end, cutoff, case, version)
    p["source_kind"] = (
        "Owned HTTP lab · simulated source APIs" if cut else "Configured sources"
    )
    if local:
        p["source_kind"] = "Owned HTTP lab · Prometheus and local rollout journal"
    p["edges"] = topology(cut) if cut else []
    p["grafana"] = inputs["grafana"]
    if p["grafana"] and labels:
        p["grafana_labels"] = labels
    p["sources"] = []
    for name, title, ref in (
        ("prometheus", "Prometheus", "P1"),
        (change_source, title_text, "G1"),
    ):
        data = inputs[name]
        arrival = utc(data["arrival_ns"]) if data["arrival_ns"] else None
        p["sources"].append(
            {
                "name": title,
                "status": data["status"],
                "message": data["message"],
                "arrival": arrival,
                "ref": ref,
            }
        )
        p["evidence"].append(
            {
                "ref": ref,
                "digest": sha256(
                    canonical([start, end, cutoff, name, data])
                ).hexdigest(),
                "detail": f"{title} · {data['message']} Range {utc(start * SECOND)} to {utc(end * SECOND)}.",
            }
        )
    p["observations"] = [
        {
            "service": r["service"],
            "revision": r["revision"],
            "time": utc(int(r["observed_s"] * SECOND)),
            "arrival": utc(inputs["prometheus"]["arrival_ns"]),
            "requests": r["requests"],
            "errors": r["errors"],
            "latency_ms": round(r["latency_ms"], 3),
            "source": "Prometheus",
            "ref": "P1",
        }
        for r in inputs["prometheus"]["rows"]
    ]
    if cut:
        for entry in cut.rows:
            o = entry.observation
            p["observations"].append(
                {
                    "service": o.service,
                    "revision": o.revision,
                    "time": utc(o.event_ns),
                    "arrival": utc(entry.arrived_ns),
                    "latency_ms": round(o.duration_ns / MS, 3),
                    "requests": 1,
                    "errors": int(o.error),
                    "source": "OTel",
                    "ref": f"E{SERVICES.index(o.service) + 1}",
                }
            )
    p["releases"] = []
    for release in inputs[change_source]["deployments"]:
        stamp = utc(int(release["time_s"] * SECOND))
        p["releases"].append(
            {
                **{
                    k: release[k]
                    for k in ("sha", "revision", "service", "state", "environment")
                },
                "time": stamp,
                "ref": "G1",
            }
        )
        p["timeline"].append(
            {
                "time": stamp,
                "label": f"{title_text} · {release['service']} {release['revision']} · {release['state']}",
            }
        )
        if not cut and release["state"] == "success":
            p["deployment"] = stamp
    p["timeline"].sort(key=lambda event: event["time"])
    p["similar"] = _relations(p, history)
    match_ids = {m["id"] for m in p["similar"]}
    context = [
        (x["id"], x["cutoff"], x["services"]) for x in history if x["id"] in match_ids
    ]
    p["evidence"].append(
        {
            "ref": "H1",
            "digest": sha256(canonical([p["services"], context])).hexdigest(),
            "detail": "Shared threshold crossings with earlier decisions in this run. Prior diagnoses are excluded.",
        }
    )
    p["answers"] = _answers(p)
    return p
