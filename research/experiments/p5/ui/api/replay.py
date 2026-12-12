"""Read-only P2 playback. Vercel Authentication is required at the project edge."""

import json
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic
from urllib.parse import parse_qsl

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
recent: list[float] = []


def analyze(case, step):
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


def admitted():
    # Local burst ceiling per warm instance. Edge authentication remains mandatory.
    with lock:
        now = monotonic()
        recent[:] = [t for t in recent if now - t < 60]
        if len(recent) >= 180:
            return False
        recent.append(now)
        return True


def route(env):
    if env["REQUEST_METHOD"] != "GET":
        return "405 Method Not Allowed", {"error": "Read only"}
    if env.get("HTTP_SEC_FETCH_SITE") == "cross-site":
        return "403 Forbidden", {"error": "Same origin required"}
    if not admitted():
        return "429 Too Many Requests", {"error": "Retry in one minute"}
    query = env.get("QUERY_STRING", "")
    if query == "health=1":
        return "200 OK", {"status": "ok", "profile": "synthetic-replay"}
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
    return "200 OK", analyze(case, int(minute))


def app(environ, start_response):
    try:
        status, data = route(environ)
        body = json.dumps(data, allow_nan=False).encode()
    except (TypeError, ValueError, KeyError, IndexError, ArithmeticError, RuntimeError):
        status, body = "503 Service Unavailable", b'{"error":"Replay unavailable"}'
    headers = [
        ("Content-Type", "application/json"),
        ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"),
        ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
    ]
    if status.startswith("405"):
        headers.append(("Allow", "GET"))
    start_response(status, headers)
    return [body]
