"""Deterministic support for a scoped trigger observation and exact citation spans."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from aegis.detection import detect
from aegis.ingestion import ClosedModel, Digest, StableID
from aegis.investigation import Investigation
from aegis.replay import LIMIT_MS, case_windows


class Anchor(ClosedModel):
    passage_id: UUID
    revision: Annotated[int, Field(ge=1)]
    content_sha256: Digest
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(gt=0)]
    quote: Annotated[str, Field(min_length=1, max_length=2048)]


class Claim(ClosedModel):
    kind: Literal["observed_latency", "causal_mechanism"]
    service: StableID
    cutoff: AwareDatetime
    observation_sha256: Digest
    latency_ms: Annotated[float, Field(ge=0)]
    anchor: Anchor | None = None


@dataclass(frozen=True)
class Decision:
    decision: Literal["supported", "abstained"]
    reason: str
    reference_valid: bool = False
    sample_count: int | None = None


def valid_anchor(store: Investigation, incident_id: UUID, anchor: Anchor) -> bool:
    rows = store.passages(incident_id, anchor.passage_id)
    return len(rows) == 1 and _matches_anchor(rows[0], anchor)


def _matches_anchor(passage: dict, anchor: Anchor) -> bool:
    body = passage["body"].encode("utf-8")
    lo, hi = (
        anchor.start - passage["offset_start"],
        anchor.end - passage["offset_start"],
    )
    return (
        0 <= lo < hi <= len(body)
        and passage["revision"] == anchor.revision
        and passage["content_sha256"]
        == anchor.content_sha256
        == hashlib.sha256(body).hexdigest()
        and body[lo:hi] == anchor.quote.encode("utf-8")
    )


def verify(store: Investigation, run_id: UUID, claim: Claim, *, root: Path) -> Decision:
    checkpoint = store.verification_checkpoint(run_id)
    if checkpoint is None:
        return Decision("abstained", "observation_unavailable")
    if checkpoint["abstention"]:
        return Decision("abstained", checkpoint["abstention"])
    incident_id = checkpoint["incident_id"]
    incident = store.get_incident(incident_id)
    if (
        incident is None
        or checkpoint["incident_revision"] != incident["detection_revision"]
    ):
        return Decision("abstained", "observation_unavailable")
    evidence = checkpoint["evidence"]
    try:
        case, windows = case_windows(store, incident["case_id"], root)
    except (OSError, ValueError):
        return Decision("abstained", "partition_unavailable")
    alerts = detect(windows, latency_limit=LIMIT_MS)
    if not alerts or (alerts[0].service, alerts[0].start) != (
        claim.service,
        claim.cutoff,
    ):
        return Decision("abstained", "observation_mismatch")
    trigger = next(w for w in windows if w.cutoff == alerts[0].start)
    count = trigger.counts[claim.service][0]
    if (
        case["observation_sha256"] != claim.observation_sha256
        or evidence["observation_sha256"] != claim.observation_sha256
        or evidence["service"] != claim.service
        or datetime.fromisoformat(evidence["cutoff"]) != claim.cutoff
        or trigger.values[claim.service][0] != claim.latency_ms
        or evidence["latency_ms"] != claim.latency_ms
        or not count
        or evidence["sample_count"] != count
    ):
        return Decision("abstained", "observation_mismatch")
    current = store.verification_checkpoint(
        run_id, passage_id=claim.anchor.passage_id if claim.anchor else None
    )
    if (
        current is None
        or current["incident_id"] != incident_id
        or current["evidence"] != evidence
        or current["scope"] != checkpoint["scope"]
        or current["incident_revision"] != checkpoint["incident_revision"]
    ):
        return Decision("abstained", "observation_unavailable")
    if current["abstention"]:
        return Decision("abstained", current["abstention"])
    resolved = claim.anchor is not None
    if claim.anchor is not None and (
        current["passage"] is None
        or not _matches_anchor(current["passage"], claim.anchor)
    ):
        return Decision("abstained", "citation_unavailable")
    if claim.kind == "causal_mechanism":
        return Decision("abstained", "causal_support_missing", resolved)
    return Decision("supported", "measured_trigger", resolved, count)


def verify_checkpoint(
    store: Investigation, run_id: UUID, evidence: dict | None, root: Path
) -> Decision:
    if evidence is None:
        return Decision("abstained", "observation_unavailable")
    return verify(
        store,
        run_id,
        Claim(
            kind="observed_latency",
            service=evidence["service"],
            cutoff=datetime.fromisoformat(evidence["cutoff"]),
            latency_ms=evidence["latency_ms"],
            observation_sha256=evidence["observation_sha256"],
        ),
        root=root,
    )
