"""Read-only P2 playback and recorded cohort comparison. Vercel Authentication is required at the project edge."""

import json
import sys
from bisect import bisect_right
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from math import isfinite
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Any
from urllib.parse import parse_qsl
from uuid import uuid4

from aegis.detection import CHANNELS, causal_windows, detect, rank

# Newly authored synthetic 1-minute inputs. No archived observations or grades.
LATENCY = {
    "checkout": (89, 95, 92, 87, 100, 146, 272, 418, 386, 313, 178, 104),
    "cart": (62, 59, 66, 64, 82, 221, 343, 302, 241, 106, 72, 61),
}
BASE = {"checkout": 92, "cart": 64, "payments": 108, "gateway": 42}
START = datetime(2026, 1, 1, tzinfo=UTC)
LIMIT = 200
lock = Lock()
capacity = BoundedSemaphore(8)
recent: list[float] = []


def analyze(case: str, step: int) -> dict[str, Any]:
    series = {}
    rows = []
    for service, center in BASE.items():
        samples = []
        for i in range(step):
            latency = (
                LATENCY[case][i]
                if case == service
                else center + (i * 7 + center) % 13 - 6
            )
            errors = max(0, (latency - 150) // 25)
            count = 120 + i % 5
            samples.append([latency, errors, count])
            event = START + timedelta(minutes=i)
            for metric, value in zip(
                CHANNELS, (latency, errors / count, count), strict=True
            ):
                rows.append(
                    {
                        "service": service,
                        "event_time": event,
                        "arrived_at": event,
                        "metric": metric,
                        "value": value,
                    }
                )
        series[service] = samples
    windows = causal_windows(rows, START, START + timedelta(minutes=step))
    alerts = detect(windows, latency_limit=LIMIT)
    candidates = rank(
        windows[-1],
        {s: (v, 0, 122) for s, v in BASE.items()},
        {s: (15, 0.01, 10) for s in BASE},
    )
    if (
        len(candidates) != len(BASE)
        or {c.service for c in candidates} != set(BASE)
        or any(
            c.channel not in CHANNELS or not isfinite(c.score) or c.score < 0
            for c in candidates
        )
    ):
        raise ValueError("invalid ranking")
    return {
        "case": case,
        "step": step,
        "series": series,
        "limit": LIMIT,
        "alerts": [
            {
                "service": a.service,
                "minute": int((a.start - START).total_seconds() / 60) + 1,
            }
            for a in alerts
        ],
        "ranking": [
            {"service": c.service, "channel": c.channel, "score": round(c.score, 2)}
            for c in candidates
        ],
        "inference": "disabled",
        "synthetic": True,
    }


# Only published cohort aggregates, ordered by session. No raw trace interchange.
# research/experiments/controlled/{RESULTS,README}.md, first decisions A–D.
MEDIANS = {
    "A": ((0.58, 85.18), (0.81, 87.28)),
    "B": ((1.64, 1.40), (1.26, 1.39)),
    "C": (),
    "D": ((0.96, 1.07), (0.41, 0.48)),
}


def comparison(key: str) -> dict[str, Any]:
    """Compare public measurements. The private trace diagnosis stays in the lab."""
    sessions = [
        {"session": i, "v1": old, "v2": new, "delta": round(new - old, 2)}
        for i, (old, new) in enumerate(MEDIANS[key], 1)
    ]
    inventory_failures = 16 if key == "B" else None
    evidence = {
        "E1": "Gateway → checkout → inventory. Each run used 16 warm-ups followed by eight requests per checkout revision.",
        "E2": " ".join(
            f"Session {s['session']} checkout medians were {s['v1']:.2f} ms for v1 and {s['v2']:.2f} ms for v2."
            for s in sessions
        )
        or "Only 80/96 spans reached the first decision in each run. The 16 comparison inventory spans were delayed.",
        "E3": {
            "A": "No checkout errors. Inventory medians stayed below 0.2 ms.",
            "B": f"In each run v1 and v2 both failed 8/8 requests. Inventory failed {inventory_failures}/16.",
            "C": "Both initial decisions withheld a lead. The published first cut lacks a paired inventory comparison.",
            "D": "No errors or incident leads were reported in either run.",
        }[key],
        "E4": "Checkout v2 entered the comparison window. The lab required a gap of at least 25 ms or 25 percentage points in errors, with a stable v1 control and no shared breach, for a release lead.",
    }
    lead = None
    if not sessions:
        status, headline = "Withheld", "Wait for the missing inventory spans"
        support = "A rollout coincided with a symptom. The dependency comparison is incomplete."
        against = "An upstream wait could include inventory time. Timing alone cannot implicate v2."
        next_step = "Check exporter delivery. Compare a later cutoff separately and preserve this one."
        comparison_text = evidence["E2"]
    else:
        comparison_text = " ".join(
            f"Session {s['session']} had a v2 minus v1 gap of {s['delta']:+.2f} ms."
            for s in sessions
        )
        if inventory_failures == 16:
            status, lead = "Dependency candidate", "inventory"
            headline = "Inspect shared inventory failures first"
            support = "Both checkout versions failed every request, as did their common dependency."
            against = "The small checkout timing gap changes direction between runs. The counts alone cannot explain why inventory failed."
            next_step = "Check inventory responses on matched v1 and v2 requests before investigating revision-specific work."
        elif all(s["delta"] >= 25 for s in sessions):
            status, lead = "Release candidate", "checkout"
            headline = "Investigate the new checkout revision"
            support = "The v2 median exceeds v1 by at least 25 ms in both runs. Inventory medians stayed low."
            against = "An aggregate median can hide slow child calls. These small cohorts cannot exclude different request mixes."
            next_step = "Compare checkout work outside the inventory call on matched traces in the local lab."
        else:
            status, headline = "Quiet control", "No incident lead"
            support = (
                "Neither session shows a 25 ms revision gap or any request errors."
            )
            against = "A median can hide isolated slow requests in either cohort."
            next_step = (
                "Review another window before treating the two revisions as equivalent."
            )
    if not sessions:
        strength = (
            "Incomplete comparison. Missing child observations prevent attribution."
        )
    elif lead:
        strength = "Repeated pattern in two small samples. Unobserved waits and request mix can change the interpretation."
    else:
        strength = "No sustained revision gap in these samples. Individual requests may differ."
    answers = [
        {
            "question": "How do v1 and v2 compare?",
            "text": comparison_text,
            "refs": ["E2"],
        },
        {
            "question": "Did v2 cause this?",
            "text": support + " The observations do not establish cause.",
            "refs": ["E2", "E3", "E4"],
        },
        {
            "question": "What could change the decision?",
            "text": against,
            "refs": ["E1", "E2", "E3"],
        },
        {
            "question": "What should I check next?",
            "text": next_step,
            "refs": ["E1", "E3"],
        },
        {
            "question": "What recovery should a human review?",
            "text": "No recovery is authorized by this recording. "
            + next_step
            + " A separate isolated trial needs fresh evidence, a scoped human signature and independent checks after execution.",
            "refs": ["E1", "E2", "E3", "E4"],
        },
    ]
    return {
        "strength": strength,
        "strength_refs": ["E2", "E3", "E4"],
        "profile": "recorded-aggregates",
        "case": key,
        "lead": lead,
        "source": "Controlled release study · 12 December 2026 · sessions 1 and 2 · first decisions",
        "status": status,
        "headline": headline,
        "sessions": sessions,
        "answers": answers,
        "evidence": evidence,
        "support": support,
        "against": against,
        "next": next_step,
    }


class Busy(Exception):
    """All computation slots are occupied."""


def bounded_analysis(case: str, step: int) -> dict[str, Any]:
    if not capacity.acquire(blocking=False):
        raise Busy
    try:
        return analyze(case, step)
    finally:
        capacity.release()


def admitted() -> bool:
    # Local burst ceiling per warm instance. Edge authentication remains mandatory.
    with lock:
        now = monotonic()
        del recent[: bisect_right(recent, now - 60)]
        if len(recent) >= 180:
            return False
        recent.append(now)
        return True


@lru_cache(maxsize=36)
def payload(case: str, minute: int) -> bytes:
    """Only immutable, version-local synthetic JSON. Never cache a probe or header."""
    return json.dumps(bounded_analysis(case, minute), allow_nan=False).encode()


def route(env: Mapping[str, str]) -> tuple[str, dict[str, Any] | bytes]:
    if env["REQUEST_METHOD"] != "GET":
        return "405 Method Not Allowed", {"error": "Read only"}
    query = env.get("QUERY_STRING", "")
    # Authentication redirects may retain the initiating site's Fetch Metadata.
    probe_navigation = (
        query in ("health=1", "ready=1")
        and env.get("HTTP_SEC_FETCH_MODE") == "navigate"
        and env.get("HTTP_SEC_FETCH_DEST") == "document"
    )
    if not probe_navigation and env.get("HTTP_SEC_FETCH_SITE") not in (
        None,
        "same-origin",
        "none",
    ):
        return "403 Forbidden", {"error": "Same origin required"}
    if not admitted():
        return "429 Too Many Requests", {"error": "Retry in one minute"}
    if query == "health=1":
        return "200 OK", {"status": "ok", "profile": "synthetic-replay"}
    if query == "ready=1":
        probe = bounded_analysis("checkout", 8)
        if (
            probe["alerts"] != [{"service": "checkout", "minute": 7}]
            or probe["ranking"][0]["service"] != "checkout"
            or probe["series"]["checkout"][-1][0] != 418
        ):
            raise ValueError("unexpected replay result")
        return "200 OK", {"status": "ready", "profile": "synthetic-replay"}
    invalid = "400 Bad Request", {"error": "Unknown replay selection"}
    if len(query) > 80:
        return invalid
    try:
        pairs = parse_qsl(
            query, keep_blank_values=True, strict_parsing=True, max_num_fields=2
        )
    except ValueError:
        return invalid
    opts = dict(pairs)
    if len(pairs) == 1 and opts.get("record") in MEDIANS:
        if not capacity.acquire(blocking=False):
            raise Busy
        try:
            return "200 OK", comparison(opts["record"])
        finally:
            capacity.release()
    case = opts.get("case", "checkout")
    minute = opts.get("step", "9")
    if (
        len(opts) != len(pairs)
        or opts.keys() - {"case", "step"}
        or case not in (*LATENCY, "steady")
        or minute not in {str(i) for i in range(1, 13)}
    ):
        return invalid
    return "200 OK", payload(case, int(minute))


def app(environ: Mapping[str, str], start_response: Callable) -> list[bytes]:
    started = monotonic()
    request_id = str(uuid4())
    event = "replay_request"
    try:
        status, data = route(environ)
        body = (
            data
            if isinstance(data, bytes)
            else json.dumps(data, allow_nan=False).encode()
        )
    except (
        Busy,
        TypeError,
        ValueError,
        LookupError,
        ArithmeticError,
        RuntimeError,
        OSError,
        AttributeError,
    ) as exc:
        # At the WSGI boundary, never send or log request data or exception text.
        event = "replay_busy" if isinstance(exc, Busy) else "replay_unavailable"
        status, body = "503 Service Unavailable", b'{"error":"Replay unavailable"}'
    elapsed = round((monotonic() - started) * 1000, 3)
    query = environ.get("QUERY_STRING", "")
    probe = (
        "health" if query == "health=1" else "ready" if query == "ready=1" else "replay"
    )
    record = {
        "event": event,
        "route": probe,
        "status": int(status[:3]),
        "duration_ms": elapsed,
        "request_id": request_id,
    }
    try:
        sys.stderr.write(json.dumps(record) + "\n")
    except (OSError, ValueError, AttributeError):
        pass  # Unavailable log sinks must not break playback.
    headers = [
        ("X-Request-ID", request_id),
        ("Server-Timing", f"app;dur={elapsed}"),
        ("Content-Type", "application/json"),
        ("Cache-Control", "no-store"),
        ("Cross-Origin-Resource-Policy", "same-origin"),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
    ]
    if status.startswith("429"):
        headers.append(("Retry-After", "60"))
    if status.startswith("503"):
        headers.append(("Retry-After", "1"))
    if status.startswith("405"):
        headers.append(("Allow", "GET"))
    start_response(status, headers)
    return [body]
