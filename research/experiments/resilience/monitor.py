"""Reduce one bounded window of replay application events without retaining identifiers."""

import json
import sys
from math import ceil, isfinite
from uuid import UUID


def evaluate(lines):
    ids = set()
    durations = []
    alerts = set()
    for line in lines:
        if len(line) > 512 or len(ids) >= 10000:
            raise ValueError("window limit")
        row = json.loads(line)
        if set(row) != {"duration_ms", "request_id", "event", "route", "status"}:
            raise ValueError("unexpected fields")
        duration = row["duration_ms"]
        key = UUID(row["request_id"])
        code = row["status"]
        if (
            key in ids
            or key.version != 4
            or not isfinite(duration)
            or duration < 0
            or row["route"] not in {"replay", "ready", "health"}
            or code not in {200, 400, 403, 405, 429, 503}
        ):
            raise ValueError("invalid trace")
        ids.add(key)
        if code == 503:
            alerts.add("capacity" if row["event"] == "replay_busy" else "unavailable")
        if code == 429:
            alerts.add("throttled")
        if code == 200:
            durations.append(duration)
    if not ids:
        alerts.add("missing")
    if durations and sorted(durations)[ceil(0.95 * len(durations)) - 1] > 250:
        alerts.add("latency")
    return sorted(alerts)


if __name__ == "__main__":
    try:
        result = evaluate(sys.stdin)
    except (ValueError, TypeError, AttributeError, KeyError, OverflowError):
        result = ["invalid"]
    print(json.dumps(result))
    sys.exit(int(bool(result)))
