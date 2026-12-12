"""Read-only summaries for the signed half-hour run. Do not print owner IDs."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from statistics import median
from uuid import UUID

from aegis.live.archive import Archive
from aegis.live.ledger import read_private, verified
from aegis.live.session import restore
from research.experiments.stack.sustain import percentile


def summarize(study: Archive):
    data = study.read("scores")
    samples = []
    for index, expected in enumerate(data["chunks"]):
        blob = read_private(study.directory / f"samples-{index * 200}")
        if sha256(blob).hexdigest() != expected:
            raise ValueError("altered measurements")
        item = verified(study.id, study.key, blob)
        if item["index"] != len(samples):
            raise ValueError("missing measurements")
        samples.extend(item["samples"])
    windows = data["windows"]
    if (
        not samples
        or len(windows) != 60
        or len({row["receipt"] for row in windows}) != 60
    ):
        raise ValueError("incomplete workload")
    for w in windows:
        archive = Archive.open(study.directory.parent, UUID(w["receipt"]))
        (packet,) = restore(archive)
        if (
            len(packet["observations"]) != w["samples"]
            or packet["sources"][0]["status"] != w["state"]
        ):
            raise ValueError("inconsistent receipts")

    def bounds(key):
        vals = [s[key] for s in samples]
        return [vals[0], min(vals), max(vals), vals[-1]]

    def latencies(values):
        return [round(percentile(values, p), 3) for p in (0.5, 0.95, 0.99)]

    return {
        "seconds": data["duration"],
        "orders": len(data["latency_ms"]),
        "tps": len(data["latency_ms"]) / data["duration"],
        "errors": data["errors"],
        "http_ms": latencies(data["latency_ms"]),
        "observed": len(data["lag_ms"]),
        "retrieval_ms": latencies(data["lag_ms"]),
        "cold_reader_ms": latencies([w["reader_ms"] for w in windows]),
        "windows": len(windows),
        "ok": sum(w["state"] == "ok" for w in windows),
        "resets": data["resets"],
        "restart": data["restart"],
        "outage": data["outage"],
        "samples": len(samples),
        "cpu_seconds": samples[-1]["cpu"],
        "elapsed": samples[-1]["elapsed"],
        "median_rss_first_last": [
            median(s["rss"] for s in batch) for batch in (samples[:50], samples[-50:])
        ],
        "host": {
            key: bounds(key)
            for key in (
                "rss",
                "processes",
                "pressure_free_pct",
                "free_and_speculative_bytes",
                "swap_mib",
                "bytes",
                "free_disk",
            )
        },
        "totals": {
            k: sum(w[k] for w in windows)
            for k in ("requests", "samples", "missing", "extra", "duplicates")
        },
    }


if __name__ == "__main__":
    print(json.dumps(summarize(Archive.open(Path(sys.argv[1]), UUID(sys.argv[2])))))
