"""Bounded snapshot adapter for one trusted local project.

load_config accepts only an owner-controlled JSON file. fetch accepts UTC epoch seconds,
never a URL, query or credential supplied via the viewer. Source errors are independent.
Only 'ok' projections are complete. Never treat retained partial measurements as healthy.
"""

import hashlib
import time

from aegis.partitions import canonical

from . import github, prometheus
from .config import Config, load_config
from .transport import SourceError

__all__ = ["Config", "fetch", "load_config"]


def _source(config: Config, name: str, start: int, end: int):
    if name == "prometheus":
        query, key = prometheus.query, "rows"
        scope = [
            config.prometheus,
            dict(config.services),
            config.step_s,
            config.fresh_s,
        ]
    else:
        query, key = github.query, "deployments"
        scope = [config.github, config.repository, config.environment, config.service]
    records = []
    try:
        state, records = query(config, start, end)
    except SourceError as exc:
        state = str(exc)
    except (
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        AttributeError,
        RecursionError,
        OSError,
    ):
        state = "invalid"
    arrival = time.time_ns()
    messages = {
        "ok": "Connected. Measurements received."
        if name == "prometheus"
        else "Deployment statuses received.",
        "missing": (
            "One or more services or gauges have no samples."
            if name == "prometheus"
            else "No verified deployment status in this interval."
            if config.github
            else "No GitHub source configured."
        ),
        "stale": "Source timestamps exceed the freshness limit. Check exporter delivery.",
        "denied": "Check the registered origin, read access and private token file.",
        "invalid": "Unexpected or incomplete source data. Check mapping, units and range.",
        "unavailable": "Connection failed. Check the source and try again later.",
    }
    fingerprint = hashlib.sha256(
        canonical(["pull/1", name, scope, start, end, state, records])
    ).hexdigest()
    return {
        "status": state,
        "message": messages[state],
        key: records,
        "digest": fingerprint,
        "arrival_ns": arrival,
    }


def fetch(config: Config, start_s: int, end_s: int) -> dict:
    """Read an inclusive 1–600 second interval with at most 121 evaluation steps."""
    if (
        type(start_s) is not int
        or type(end_s) is not int
        or not 0 < start_s < end_s <= time.time()
        or end_s - start_s > 600
        or (end_s - start_s) // config.step_s > 120
    ):
        raise ValueError(
            "Choose a past interval of 1–600 seconds with up to 121 steps."
        )
    return {
        "prometheus": _source(config, "prometheus", start_s, end_s),
        "github": _source(config, "github", start_s, end_s),
        **(
            {
                "grafana_labels": {
                    service: raw for raw, service in config.services.items()
                }
            }
            if config.grafana
            else {}
        ),
        "grafana": f"{config.grafana}?from={start_s * 1000}&to={end_s * 1000}"
        if config.grafana
        else None,
    }
