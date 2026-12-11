"""Replay ten closed, real-time guest measurements through the native incident system."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from aegis.lab import FIXTURE


def packet(raw, acquired):
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) != 10:
        raise ValueError("incomplete_trial")
    observations = []
    times = []
    for minute, row in enumerate(rows):
        if (
            row["minute"] != minute
            or type(row["requests"]) is not int
            or row["requests"] != 60
            or type(row["errors"]) is not int
            or not 0 <= row["errors"] <= row["requests"]
            or type(row["p95_ms"]) is not int
            or row["p95_ms"] <= 0
        ):
            raise ValueError("invalid_minute")
        now = datetime.fromtimestamp(row["observed_epoch"], tz=UTC)
        if times and not 58 <= (now - times[-1]).total_seconds() <= 62:
            raise ValueError("irregular_minute")
        times.append(now)
        for metric, unit, value in (
            ("requests", "count", row["requests"]),
            ("latency", "ms", row["p95_ms"]),
            ("error_rate", "ratio", row["errors"] / row["requests"]),
        ):
            observations.append(
                {
                    "stream": "checkout",
                    "event_time": now.isoformat(),
                    "arrived_at": now.isoformat(),
                    "metric": metric,
                    "unit": unit,
                    "value": value,
                }
            )
    artifact = json.dumps(
        {"schema_version": "telemetry.v1", "observations": observations}
    ).encode()
    manifest = json.loads((FIXTURE / "manifest.json").read_bytes())
    end = times[-1] + timedelta(microseconds=1)
    if acquired.tzinfo is None or acquired < end:
        raise ValueError("future_trial")
    manifest.update(
        external_case_id="probe-" + hashlib.sha256(raw).hexdigest()[:16],
        source_uri="fixture://owned/container.json",
        source_sha256=hashlib.sha256(artifact).hexdigest(),
        source_bytes=len(artifact),
        availability_basis="measured",
        acquired_at=acquired.isoformat(),
        interval_seconds=60,
        window_start=times[0].isoformat(),
        window_end=end.isoformat(),
        service_map=[{"stream": "checkout", "service": "checkout"}],
    )
    return json.dumps(manifest).encode(), artifact


def investigate_probe(roles, partitions: Path, raw: bytes, acquired: datetime) -> dict:
    from aegis.ingestion import ingest_registered
    from aegis.investigation import Investigation
    from aegis.offline_graph import investigate
    from aegis.replay import describe, replay
    from aegis.store import FoundationStore

    store = FoundationStore(roles["a_ingestor"])
    case = ingest_registered(
        *packet(raw, acquired), store_root=partitions, tenant_id=store.tenant_id()
    )
    incident = replay(store, store.ingest(case)["case_id"], partitions)
    if incident is None:
        return {"triggered": False}
    record = store.get_incident(incident)
    if record is None:
        raise ValueError("incident_unavailable")
    diagnosis = describe(store, record, partitions)
    run = Investigation(roles["a_ingestor"]).start(incident, 1)
    report = investigate(Investigation(roles["a_worker"]), run, partitions)
    return {
        "triggered": True,
        "candidates": diagnosis["candidates"],
        "evidence": diagnosis["evidence"],
        "observation": report["observation"],
        "cause": report["decision"],
        "permitted_actions": diagnosis["permitted_actions"],
    }
