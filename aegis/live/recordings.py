"""Guard adapter arrivals and summarize window gauges without manufacturing traces."""

from statistics import median

from aegis.live.ledger import SERVICES
from aegis.live.measures import LIMIT, utc

SECOND = 1_000_000_000


def visible(inputs: dict, start: int, end: int, cutoff: int) -> dict:
    if not 0 < end - start <= 600 or end * SECOND > cutoff:
        raise ValueError("invalid investigation range")
    out = {"grafana": inputs["grafana"]}
    changes = "rollout" if "rollout" in inputs else "github"
    for name, field in (("prometheus", "rows"), (changes, "deployments")):
        data = inputs[name]
        received = data.get("arrival_ns")
        rows = data.get(field, [])
        if (
            not received
            or received > cutoff
            or any(
                not start <= row["time_s"] <= end
                or row.get("observed_s", row["time_s"]) > min(end, received / SECOND)
                or row["time_s"] > received / SECOND
                for row in rows
            )
        ):
            out[name] = {
                "status": "missing",
                "message": "No valid response by this cutoff.",
                "arrival_ns": None,
                field: [],
            }
        else:
            out[name] = data
    return out


def _median(rows):
    return round(median(r["latency_ms"] for r in rows), 3) if rows else None


def _rate(rows):
    return sum(r["errors"] for r in rows) / max(1, sum(r["requests"] for r in rows))


def correlate(events: list[dict], rows: list[dict], crossings: list[float]) -> str:
    """Describe the most recent observed status without inferring exposure from timing."""
    if not events:
        return "No verified release event is available."
    event = max(events, key=lambda e: (e["time_s"], e["id"]))
    name = f"{event['service']} {event['revision']}"
    if event["state"] != "success":
        return f"{name} has status {event['state']}. Successful rollout is unverified."
    if crossings and event["time_s"] > min(crossings):
        return f"{name} succeeded after the first observed crossing. Check earlier changes."
    samples = [
        r
        for r in rows
        if r["service"] == event["service"]
        and r["observed_s"] >= event["time_s"]
        and r["requests"]
    ]
    exposed = [r for r in samples if r["revision"] == event["revision"]]
    if not exposed:
        return f"{name} has no measured exposure after the change."
    controls = [r for r in samples if r["revision"] != event["revision"]]
    info = f"{name} recorded a median of {_median(exposed)} ms for matching revision labels."
    if controls:
        return (
            info
            + f" Other revisions measured {_median(controls)} ms. Overlap and traffic mix are unverified."
        )
    return info + " No other revision was observed after this status."


def metrics(
    inputs: dict, start: int, end: int, cutoff: int, case: int, version: int
) -> dict:
    """A recording is an aggregate, never a synthetic observation or an exposure proof."""
    prom = inputs["prometheus"]
    rows = prom["rows"]
    midpoint = (start + end) / 2
    services, affected, missing = [], [], []
    crossings = []
    if prom["status"] != "ok":
        missing.append(
            f"Prometheus is {prom['status']}. Verify reachability and sample age."
        )
    for service in SERVICES:
        # Repeated evaluations of a held gauge do not represent more requests.
        unique = {
            (r["revision"], r["observed_s"]): r
            for r in rows
            if r["service"] == service
            and r["requests"] > 0
            and r["observed_s"] >= start
        }
        baseline = [r for r in unique.values() if r["observed_s"] < midpoint]
        current = [r for r in unique.values() if r["observed_s"] >= midpoint]
        prior, now = _median(baseline), _median(current)
        hit = False
        if prior is None or now is None:
            missing.append(f"Missing baseline or recent traffic for {service}.")
        else:
            hit = now - prior >= LIMIT or _rate(current) - _rate(baseline) >= 0.25
            if hit:
                affected.append(service)
                crossings.extend(
                    r["observed_s"]
                    for r in current
                    if r["latency_ms"] - prior >= LIMIT
                    or _rate([r]) - _rate(baseline) >= 0.25
                )
        services.append(
            {
                "service": service,
                "affected": hit,
                "latency_ms": now,
                "baseline_ms": prior,
                "count": sum(r["requests"] for r in current),
                "errors": sum(r["errors"] for r in current),
                "ref": "P1",
            }
        )
    if affected:
        missing.append(
            "Aggregate metrics do not identify parent spans or isolate a revision effect."
        )
    if inputs["github"]["status"] != "ok":
        missing.append("No complete deployment context at this cutoff.")
    onset = utc(int(min(crossings) * SECOND)) if crossings else None
    timeline = [
        {"time": utc(start * SECOND), "label": "Range started"},
        {"time": utc(int(midpoint * SECOND)), "label": "Recent interval"},
    ]
    if onset:
        timeline.append({"time": onset, "label": "First affected recording"})
    timeline.append({"time": utc(cutoff), "label": "Decision cutoff"})
    summary = (
        "Threshold crossed for " + ", ".join(affected) + ". Cause unresolved."
        if affected
        else "Signal coverage is incomplete. Withhold the diagnosis."
        if missing
        else "No threshold crossing in the matched measurement windows."
    )
    age = max((r["observed_s"] for r in rows), default=None)
    high = any(s["affected"] and s["errors"] >= 0.25 * s["count"] for s in services)
    association = correlate(inputs["github"]["deployments"], rows, crossings)
    return {
        "association": association,
        "id": f"{case:02d}.{version}",
        "case": case,
        "version": version,
        "cutoff": utc(cutoff),
        "deployment": None,
        "onset": onset,
        "severity": "High"
        if high
        else "Moderate"
        if affected
        else "Unknown"
        if missing
        else "None",
        "outcome": "abstain" if missing else "healthy",
        "lead": None,
        "summary": summary,
        "missing": missing,
        "confidence": "Recording-rule summaries only. No causal inference.",
        "next_step": (
            "Inspect matched request traces before attributing this change."
            if affected
            else "Check source reachability, service mappings and the recording interval."
            if missing
            else "Keep monitoring the next matched window."
        ),
        "next_refs": ["P1", "G1"],
        "services": services,
        "cohorts": [],
        "expected": None,
        "received": None,
        "freshness_ms": round((cutoff / SECOND - age) * 1000, 2) if age else None,
        "candidates": [
            {
                "name": "Source of change unresolved",
                "support": summary,
                "against": association,
                "refs": ["P1", "G1"],
            }
        ]
        if missing
        else [],
        "evidence": [],
        "timeline": timeline,
    }
