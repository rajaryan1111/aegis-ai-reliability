"""Consume absolute per-window recording rules, never difference cumulative counters.

The observed_seconds gauge records the source observation time. Evaluation steps may
repeat the same scrape under Prometheus lookback. Count that window only once.
"""

import math
import re
import time

from .config import Config, label
from .transport import get

RULES = (
    "aegis_requests",
    "aegis_errors",
    "aegis_latency_seconds",
    "aegis_observed_seconds",
)


def _number(value) -> float:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 32
        or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value)
    ):
        raise ValueError("expected string sample")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError("invalid sample")
    return number


def _samples(config: Config, series: list, start: int, end: int):
    origins = {}
    grouped: dict[tuple[int, str, str], dict[str, float]] = {}
    if not isinstance(series, list) or len(series) > 48:
        raise ValueError("too many series")
    for entry in series:
        labels = entry["metric"]
        name, service, revision = (
            labels["__name__"],
            config.services[labels["service"]],
            label(labels["revision"]),
        )
        values = entry["values"]
        if (
            name not in RULES
            or not isinstance(values, list)
            or len(values) > 121
            or "histograms" in entry
        ):
            raise ValueError("invalid series")
        for stamp, value in values:
            if (
                type(stamp) not in (float, int)
                or not start <= stamp <= end
                or (stamp - start) % config.step_s != 0
            ):
                raise ValueError("misaligned evaluation")
            identity = (int(stamp), service, revision)
            extra = {key: value for key, value in labels.items() if key != "__name__"}
            if (
                any(type(v) is not str for v in extra.values())
                or origins.setdefault(identity, extra) != extra
            ):
                raise ValueError("inconsistent recording labels")
            window = grouped.setdefault(identity, {})
            if name in window:
                raise ValueError("ambiguous service aggregation")
            window[name] = _number(value)
    return grouped


def query(config: Config, start: int, end: int) -> tuple[str, list[dict]]:
    service_regex = "|".join(k.replace(".", "[.]") for k in sorted(config.services))
    selector = '{__name__=~"' + "|".join(RULES) + '",service=~"' + service_regex + '"}'
    reply = get(
        config.prometheus,
        "/api/v1/query_range",
        {
            "query": selector,
            "start": start,
            "end": end,
            "step": config.step_s,
            "timeout": "1s",
            "limit": 49,
        },
        config.prometheus_token_file,
        time.monotonic() + 4,
    )
    if (
        reply["status"] != "success"
        or reply.get("warnings")
        or reply["data"]["resultType"] != "matrix"
    ):
        raise ValueError("invalid response")
    grouped = _samples(config, reply["data"]["result"], start, end)
    seen = {}
    rows = []
    missing = False
    for (stamp, service, revision), window in sorted(grouped.items()):
        if len(window) != len(RULES):
            missing = True
            continue
        request_count, errors, latency, observed = (window[k] for k in RULES)
        if (
            not request_count.is_integer()
            or not errors.is_integer()
            or errors > request_count
            or request_count > 10**9
            or latency > 3600
            or observed > stamp
            or observed <= 0
        ):
            raise ValueError("invalid window")
        if observed < start or not request_count:
            continue
        identity = (service, revision, observed)
        if identity in seen:
            if window != seen[identity]:
                raise ValueError("lookback conflict")
            continue
        seen[identity] = window
        rows.append(
            {
                "service": service,
                "revision": revision,
                "time_s": stamp,
                "observed_s": observed,
                "requests": int(request_count),
                "errors": int(errors),
                "latency_ms": latency * 1000,
            }
        )
        if len(rows) > 360:
            raise ValueError("too many windows")
    for service in config.services.values():
        arrivals = [r["observed_s"] for r in rows if r["service"] == service]
        if not arrivals:
            missing = True
    if missing:
        return "missing", rows
    if any(
        end - max(r["observed_s"] for r in rows if r["service"] == s) > config.fresh_s
        for s in config.services.values()
    ):
        return "stale", rows
    return "ok", rows
