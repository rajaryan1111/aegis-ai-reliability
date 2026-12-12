"""Read-only comparison. This module has no dependency on the condition controller."""

import itertools
from dataclasses import asdict, replace
from hashlib import sha256

from aegis.live.ledger import SERVICES, SOURCE, Snapshot
from aegis.live.measures import (
    COUNT,
    LIMIT,
    MS,
    breach,
    first_crossing,
    groups,
    latency,
    linked,
    rate,
    self_time,
    utc,
)
from aegis.partitions import canonical


def _ms(rows):
    return round(latency(rows), 2) if rows else None


def _comparison(rows) -> str:
    if not rows:
        return "No observations"
    return f"{latency(rows):.1f} ms median, {sum(r.error for r in rows)}/{len(rows)} errors"


def investigate(cut: Snapshot, case: int, version: int) -> dict:
    # Filter once for every projection, including citation digests and arrival summaries.
    cut = replace(
        cut,
        rows=tuple(
            e
            for e in cut.rows
            if e.observation.event_ns < cut.cutoff and e.arrived_ns <= cut.cutoff
        ),
    )
    before, now = groups(cut)
    affected = [s for s in SERVICES if breach(now[s], before[s])]
    onset = first_crossing(before, now, affected)
    deployment = (
        cut.deployment
        if cut.deployment
        and cut.deployment[0] < cut.cutoff
        and cut.deployment[1] <= cut.cutoff
        else None
    )
    latest = max(
        (o.event_ns + o.duration_ns for rows in now.values() for o in rows), default=0
    )
    age = (cut.cutoff - latest) / MS if latest else None
    missing: list[str] = []
    evidence: list[dict] = []

    def cite(detail: str, entries) -> str:
        ref = f"E{len(evidence) + 1}"
        evidence.append(
            {
                "ref": ref,
                "detail": detail,
                "digest": sha256(canonical([SOURCE, cut.cutoff, entries])).hexdigest(),
            }
        )
        return ref

    services, cohorts = [], []
    for service in SERVICES:
        baseline, current = before[service], now[service]
        for section, rows in (("baseline", baseline), ("comparison", current)):
            if len(rows) != COUNT:
                missing.append(f"{service} {section} has {len(rows)} of {COUNT} spans.")
        entries = [e for e in cut.rows if e.observation.service == service]
        arrival = utc(max(e.arrived_ns for e in entries)) if entries else "unavailable"
        ref = cite(
            f"{service} · {_comparison(current)}. Baseline {_comparison(baseline)}. "
            f"Last SDK arrival {arrival}.",
            [asdict(e) for e in entries],
        )
        services.append(
            {
                "service": service,
                "count": len(current),
                "errors": sum(r.error for r in current),
                "latency_ms": _ms(current),
                "baseline_ms": _ms(baseline),
                "affected": service in affected,
                "ref": ref,
            }
        )

    old, new = [], []
    children = {}
    for revision, cohort in (("v1", old), ("v2", new)):
        cohort.extend(o for o in now["checkout"] if o.revision == revision)
        ids = {o.trace for o in cohort}
        downstream = [o for o in now["inventory"] if o.trace in ids]
        children[revision] = downstream
        ref = cite(
            f"Checkout {revision} · {_comparison(cohort)}. "
            f"Linked inventory · {_comparison(downstream)}.",
            [asdict(e) for e in cut.rows if e.observation.trace in ids],
        )
        cohorts.append(
            {
                "revision": revision,
                "count": len(cohort),
                "errors": sum(o.error for o in cohort),
                "latency_ms": _ms(cohort),
                "inventory_ms": _ms(downstream),
                "ref": ref,
            }
        )
    marker = utc(deployment[0]) if deployment else None
    cite(
        f"Checkout v2 rollout at {marker}, registered {utc(deployment[1])}."
        if deployment
        else "No verified release record at this cutoff.",
        deployment,
    )
    if not deployment:
        missing.append("The deployment record has not arrived.")
    elif deployment[0] != cut.boundary or any(o.event_ns < deployment[0] for o in new):
        missing.append("The rollout and comparison window do not align.")
    if (
        len(old) != COUNT // 2
        or len(new) != COUNT // 2
        or any(o.revision != "v1" for o in before["checkout"])
    ):
        missing.append("Balanced v1 and v2 exposure with a v1 baseline is unavailable.")
    if age is None or age > 5000:
        missing.append("No comparison span ended in the last five seconds.")
    complete = linked(now) and linked(before)
    if not complete:
        missing.append(
            "The gateway → checkout → inventory trace chain is incomplete or inconsistent."
        )
    if any(rate(b) >= 0.25 for b in before.values()):
        missing.append("The baseline already contains frequent failures.")

    contrast = breach(new, old)
    child_contrast = breach(children["v2"], children["v1"])
    if contrast and child_contrast:
        missing.append(
            "The v2 inventory contrast could explain the checkout difference."
        )
    shared = "inventory" in affected
    old_bad = breach(old, before["checkout"])
    excess: list[str] = []
    if complete:
        for parent, child in itertools.pairwise(SERVICES):
            if (
                self_time(now, parent, child) - self_time(before, parent, child)
                >= LIMIT
                or rate(now[parent]) - rate(now[child]) >= 0.25
            ):
                excess.append(parent)
    if shared and (excess or contrast):
        missing.append(
            "Shared impairment and additional upstream differences need separate checks."
        )
    if len(excess) > 1 or (contrast and old_bad):
        missing.append("Multiple changes prevent isolation of a single cause.")
    if affected and not shared and not excess and not contrast:
        missing.append("No distinct source of the upstream symptom was isolated.")

    if missing:
        outcome, lead = "abstain", None
    elif not affected:
        outcome, lead = "healthy", None
    elif shared:
        outcome, lead = "dependency", "inventory"
    elif contrast and "checkout" in affected and "gateway" not in excess:
        outcome, lead = "release", "checkout"
    elif len(excess) == 1 and not contrast:
        outcome, lead = "service", excess[0]
    else:
        outcome, lead = "abstain", None
        missing.append("The service and revision signals disagree.")

    release = {
        "name": "Checkout release",
        "support": (
            f"v2 has {_comparison(new)} against v1 with {_comparison(old)}."
            if marker and old and new
            else "The deployment time or matched exposure is unverified."
        ),
        "against": (
            "Linked inventory calls also differ by revision."
            if child_contrast
            else "Both revisions show impairment."
            if old_bad and breach(new, before["checkout"])
            else "The inventory signal also changed."
            if shared
            else "The sample is small and cannot rule out a workload difference."
            if contrast
            else "No qualifying v2 disadvantage was measured."
        ),
        "refs": ["E4", "E5", "E6"],
    }
    dependency = {
        "name": "Shared inventory dependency",
        "support": (
            f"Inventory shows {_comparison(now['inventory'])}. Upstream requests include its wait."
            if shared
            else "Both checkout revisions call inventory."
            if complete and old and new
            else "Paired inventory traces are unavailable."
        ),
        "against": (
            "Missing spans prevent a complete comparison."
            if not complete
            else "Inventory alone cannot explain the additional upstream difference."
            if shared and (excess or contrast)
            else "A common upstream traffic change could affect both cohorts."
            if shared
            else "Inventory did not cross the latency or error threshold."
        ),
        "refs": ["E3", "E4", "E5"],
    }
    candidates = [dependency, release] if shared else [release, dependency]
    if outcome == "healthy":
        candidates = []
        summary = "No service crossed the latency or error threshold in this window."
        step, refs = (
            "Keep the next comparison window under observation.",
            ["E1", "E2", "E3"],
        )
    elif outcome == "abstain":
        candidates.insert(
            0,
            {
                "name": "Unresolved evidence",
                "support": missing[0],
                "against": "A symptom alone cannot distinguish a rollout from a dependency issue.",
                "refs": ["E1", "E2", "E3", "E6"],
            },
        )
        summary = "Evidence is insufficient to isolate a cause."
        step = (
            "Check exporter delivery and trace links before comparing a new cutoff."
            if not complete
            else "Verify the release timestamp against first v2 exposure."
            if not marker
            else "Compare fresh matched traces and isolate time spent outside each child span."
        )
        refs = ["E1", "E2", "E3", "E6"]
    elif outcome == "release":
        summary = "Checkout v2 is the leading suspect. The v1 control and inventory stayed stable."
        step, refs = (
            "Compare v2 and v1 checkout work outside the inventory call.",
            ["E4", "E5", "E3"],
        )
    elif outcome == "dependency":
        summary = "Inventory is impaired across the rollout. Check the shared dependency first."
        step, refs = (
            "Inspect inventory duration and errors on traces from both checkout revisions.",
            ["E3", "E4", "E5"],
        )
    else:
        candidates.insert(
            0,
            {
                "name": f"{lead} local degradation",
                "support": "Time or errors increased outside the downstream call.",
                "against": "This sample does not separate local queueing from application work.",
                "refs": ["E1", "E2", "E3"],
            },
        )
        summary = (
            f"Start with {lead}. Its local work changed independently of the rollout."
        )
        step, refs = (
            f"Check {lead} processing time outside its downstream span.",
            ["E1", "E2", "E3"],
        )
    timeline = [{"time": utc(cut.boundary), "label": "Comparison started"}]
    if marker:
        timeline.append({"time": marker, "label": "Checkout v2 rollout"})
    if onset:
        timeline.append({"time": utc(onset), "label": "First affected request"})
    timeline.append({"time": utc(cut.cutoff), "label": "Decision cutoff"})
    severity = (
        "High"
        if any(rate(now[s]) >= 0.25 for s in affected)
        else "Moderate"
        if affected
        else "Unknown"
        if missing
        else "None"
    )
    return {
        "id": f"{case:02d}.{version}",
        "case": case,
        "version": version,
        "cutoff": utc(cut.cutoff),
        "deployment": marker,
        "onset": utc(onset) if onset else None,
        "severity": severity,
        "outcome": outcome,
        "lead": lead,
        "summary": summary,
        "confidence": (
            "Decision withheld. Resolve the evidence gaps first."
            if missing
            else "Limited to this matched window. Association does not establish cause."
        ),
        "missing": missing,
        "next_step": step,
        "next_refs": refs,
        "received": len(cut.rows),
        "expected": COUNT * 6,
        "freshness_ms": round(age, 2) if age is not None else None,
        "services": services,
        "cohorts": cohorts,
        "candidates": candidates,
        "evidence": evidence,
        "timeline": timeline,
    }
