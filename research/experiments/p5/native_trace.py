"""Export checkpoint-verified native incident transitions as local OTLP/JSON spans."""

import argparse
import hashlib
import json
from pathlib import Path

from research.experiments.p4.live_admission import create_file
from research.experiments.p5.guest_view import registration, snapshot

STAGES = frozenset(
    {
        "BASELINE",
        "PROPOSED",
        "DECLINED",
        "APPROVED",
        "DISPATCH_INTENT",
        "RECEIPT",
        "HEALTH_WINDOW",
        "MANUAL",
        "RESOLVED",
    }
)


def trace(rows):
    # Scope-derived trace IDs stay stable as the verified journal grows. Only
    # allowlisted measurements enter spans. Journal bodies remain private.
    first = rows[0]
    trace_id = hashlib.sha256(
        (first["tenant"] + first["target"] + first["incident"]).encode("ascii")
    ).hexdigest()[:32]
    spans = []
    for row in rows:
        stage = row["event"]
        if stage not in STAGES:
            raise ValueError("unregistered native trace stage")
        start = end = row["at_ns"]
        attrs = {"aegis.sequence": row["seq"]}
        if stage == "HEALTH_WINDOW":
            w = row["data"]["window"]
            start, end = w["start_ns"], w["end_ns"]
            if type(start) is not int or type(end) is not int or not 0 < start < end:
                raise ValueError("invalid trace window")
            for field in ("generation", "requests", "errors", "guard", "p95_ms"):
                value = w[field]
                if type(value) is not int or not 0 <= value < 2**63:
                    raise ValueError("invalid trace measurement")
                attrs["aegis." + field] = value
        spans.append(
            {
                "traceId": trace_id,
                "spanId": row["hash"][:16],
                "name": "aegis." + stage.lower(),
                "kind": 1,
                "startTimeUnixNano": str(start),
                "endTimeUnixNano": str(end),
                "attributes": [
                    {"key": k, "value": {"intValue": str(v)}} for k, v in attrs.items()
                ],
            }
        )
    return {
        "resourceSpans": [
            {
                "scopeSpans": [
                    {
                        "scope": {"name": "aegis.native.fixture", "version": "1"},
                        "spans": spans,
                    }
                ]
            }
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("publication", type=Path)
    parser.add_argument("checkpoint")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    bound = registration(args.publication)
    actual, rows = snapshot(args.publication, {**bound, "sha256": args.checkpoint})
    if actual != args.checkpoint:
        raise ValueError("export requires the exact reviewed checkpoint")
    create_file(args.output, json.dumps(trace(rows), separators=(",", ":")).encode())


if __name__ == "__main__":
    main()
