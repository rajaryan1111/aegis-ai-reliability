"""Read-only P2 playback. Vercel Authentication is required at the project edge."""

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
