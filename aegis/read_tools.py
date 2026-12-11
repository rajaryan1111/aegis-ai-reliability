"""Local resolver for the closed evidence-read protocol."""

import hashlib
import json
import re
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid5

from pydantic import Field, RootModel, model_validator

from aegis.detection import STRIDE
from aegis.ingestion import UTC_TEXT, ClosedModel, parse_closed
from aegis.replay import read_partition
from aegis.retrieval import lexical
from aegis.store import FoundationStore, ScopeDenied

MAX_RESULT_BYTES = 16 * 1024
CORPUS_SHA256 = "b553e621f40528148f9becb44a65f7796257009526a40a23172d99a09548667f"


class WindowRead(ClosedModel):
    tool: Literal["read_window"]
    service_ref: UUID
    start: str
    end: str
    channel: Literal["latency", "error_rate", "requests"]

    @model_validator(mode="after")
    def check_window(self):
        if not all(UTC_TEXT.fullmatch(t) for t in (self.start, self.end)):
            raise ValueError("invalid_window")
        if (
            not timedelta(0)
            < datetime.fromisoformat(self.end) - datetime.fromisoformat(self.start)
            <= timedelta(minutes=15)
        ):
            raise ValueError("invalid_window")
        return self


class PassageSearch(ClosedModel):
    tool: Literal["find_passages"]
    query: Annotated[str, Field(min_length=1, max_length=512)]
    limit: Annotated[int, Field(ge=1, le=10)]

    @model_validator(mode="after")
    def plain_terms(self):
        # A list of literal words and hyphenated identifiers. No query interpreter.
        if not re.fullmatch(r"[^\W_]+(?:[- ][^\W_]+)*", self.query):
            raise ValueError("invalid_query")
        return self


class EvidenceRead(ClosedModel):
    tool: Literal["read_evidence"]
    evidence_ref: UUID


Read = Annotated[WindowRead | PassageSearch | EvidenceRead, Field(discriminator="tool")]


def parse_read(raw: bytes) -> Read:
    return parse_closed(raw, RootModel[Read], 8192, "invalid_tool_request").root


def _json(value) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()


def encode_result(
    incident_id: UUID,
    valid_at: str,
    provenance: dict,
    items: list[dict],
    *,
    truncated: bool = False,
) -> bytes:
    base = {"valid_at": valid_at, "provenance": provenance, "truncated": False}
    # Both identifiers have fixed wire widths, including for an empty result.
    shell = {
        **base,
        "content_sha256": "0" * 64,
        "evidence_id": str(incident_id),
        "items": [],
    }
    used = len(_json(shell))
    prefix = []
    for item in items:
        cost = len(_json(item)) + int(bool(prefix))
        if used + cost > MAX_RESULT_BYTES:
            truncated = True
            break
        used += cost
        prefix.append(item)
    payload = {**base, "truncated": truncated, "items": prefix}
    digest = hashlib.sha256(_json(payload)).hexdigest()
    result = _json(
        {
            **payload,
            "content_sha256": digest,
            "evidence_id": str(uuid5(incident_id, digest)),
        }
    )
    if len(result) > MAX_RESULT_BYTES:
        raise ValueError("tool_result_capacity")
    return result


@lru_cache(maxsize=1)
def reviewed_passages() -> tuple[tuple, ...]:
    raw = (
        Path(__file__).resolve().parents[1] / "fixtures/runbooks/headings.json"
    ).read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORPUS_SHA256:
        raise ValueError("corpus_integrity")
    corpus = json.loads(raw)
    dates = tuple(
        datetime.fromisoformat(corpus[k])
        for k in ("acquired_at", "valid_from", "valid_until")
    )
    return tuple((body, corpus["revision"], 0, *dates) for body in corpus["passages"])


def runbook_ids(scope: tuple[UUID, UUID, UUID], index: int, revision: int):
    tenant, resource, source = scope
    document = uuid5(source, f"{tenant}/{resource}/owned/headings/{index}")
    return document, uuid5(document, str(revision))


def scoped_reviewed_passages(
    store: FoundationStore,
    incident_id: UUID,
    ref: UUID | None = None,
    *,
    registered: bool = False,
) -> dict[UUID, dict]:
    reviewed = reviewed_passages()
    eligible = {}
    for p in store.passages(
        incident_id, ref, corpus_sha256=CORPUS_SHA256 if registered else None
    ):
        entry = tuple(
            p[k]
            for k in (
                "body",
                "revision",
                "offset_start",
                "acquired_at",
                "valid_from",
                "valid_until",
            )
        )
        if entry not in reviewed:
            continue
        if registered:
            scope = (p["tenant_id"], p["resource_id"], p["source_id"])
            if (p["document_id"], p["passage_id"]) != runbook_ids(
                scope, reviewed.index(entry), p["revision"]
            ):
                raise ValueError("corpus_mismatch")
        eligible[p["passage_id"]] = p
    return eligible


def _documents(eligible: dict[UUID, dict], request: PassageSearch | EvidenceRead):
    if isinstance(request, PassageSearch):
        ranked = lexical(list(eligible.values()), request.query)
        keys = ranked[: request.limit]
    else:
        ranked = keys = list(eligible)
    rows = []
    for key in keys:
        p = eligible[key]
        item = {
            k: p[k]
            for k in ("revision", "offset_start", "offset_end", "content_sha256")
        }
        item.update(
            evidence_ref=str(key),
            document_id=str(p["document_id"]),
            valid_from=p["valid_from"].isoformat(),
            valid_until=p["valid_until"].isoformat(),
            acquired_at=p["acquired_at"].isoformat(),
        )
        if isinstance(request, EvidenceRead):
            item["body"] = p["body"]
        rows.append(item)
    return rows, len(ranked) > len(keys)


def resolve(store: FoundationStore, incident_id: UUID, raw: bytes, root: Path) -> bytes:
    request = parse_read(raw)
    incident = store.get_incident(incident_id)
    if incident is None:
        raise ScopeDenied("scope_denied")
    case = store.get_case(incident["case_id"])
    if case is None:
        raise ScopeDenied("scope_denied")
    snapshot = case["snapshot"]
    cut = incident["cutoff"]
    if cut + STRIDE <= datetime.fromisoformat(snapshot["window_end"]):
        cut += STRIDE
    provenance = {
        "tool": request.tool,
        "case_id": str(case["case_id"]),
        "revision": incident["detection_revision"],
    }
    provenance["request_sha256"] = hashlib.sha256(
        _json(request.model_dump(mode="json"))
    ).hexdigest()
    truncated = False
    eligible = None
    ref = None
    if isinstance(request, WindowRead):
        start, end = (
            datetime.fromisoformat(request.start),
            datetime.fromisoformat(request.end),
        )
        if start < datetime.fromisoformat(snapshot["window_start"]) or end > cut:
            raise ValueError("window_outside_cut")
        tenant = store.tenant_id()
        try:
            rows = read_partition(root, tenant, case["partition_sha256"])
        except OSError:
            raise ValueError("partition_unavailable") from None
        services = {
            s
            for s in {r["service"] for r in rows}
            if uuid5(incident_id, s) == request.service_ref
        }
        items = [
            {"event_time": r["event_time"].isoformat(), "value": r["value"]}
            for r in rows
            if r["service"] in services
            and r["metric"] == request.channel
            and start <= r["event_time"] < end
            and r["arrived_at"] is not None
            and r["event_time"] <= r["arrived_at"] <= end
            and r["value"] is not None
        ]
        provenance.update(
            partition_sha256=case["partition_sha256"],
            service_ref=str(request.service_ref),
            channel=request.channel,
            start=start.isoformat(),
            end=end.isoformat(),
        )
        cut = end
    else:
        ref = request.evidence_ref if isinstance(request, EvidenceRead) else None
        eligible = scoped_reviewed_passages(store, incident_id, ref)
        items, truncated = _documents(eligible, request)
        if isinstance(request, PassageSearch):
            # Passage ranking supplies references, never verification of an answer.
            provenance["answer"] = {"decision": "abstained", "reason": "retrieval_only"}
        provenance["reviewed_corpus_sha256"] = CORPUS_SHA256
    result = encode_result(
        incident_id, cut.isoformat(), provenance, items, truncated=truncated
    )
    current = store.get_incident(incident_id)
    if current is None or (current["case_id"], current["detection_revision"]) != (
        case["case_id"],
        incident["detection_revision"],
    ):
        raise ScopeDenied("scope_denied")
    if (
        eligible is not None
        and scoped_reviewed_passages(store, incident_id, ref) != eligible
    ):
        raise ValueError("passages_changed")
    return result


def _worker_main() -> int:
    import sys

    import psycopg
    from psycopg.conninfo import make_conninfo

    job = json.load(sys.stdin.buffer)
    # Bound abandoned server statements as well as the parent-enforced child lifetime.
    dsn = make_conninfo(
        job["dsn"],
        options="-c default_transaction_read_only=on -c statement_timeout=10000",
    )
    request = job["request"]
    try:
        result = json.loads(
            resolve(
                FoundationStore(dsn),
                UUID(job["incident"]),
                _json(request),
                Path(job["root"]),
            )
        )
    except ScopeDenied:
        return 3
    except (OSError, ValueError, psycopg.Error):
        return 4
    ref = (
        result["items"][0]["evidence_ref"]
        if request["tool"] == "find_passages" and result["items"]
        else None
    )
    print(json.dumps([result["content_sha256"], ref]))
    return 0


if __name__ == "__main__":
    raise SystemExit(_worker_main())
