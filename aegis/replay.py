"""Bounded, local replay of a tenant's registered latency fixture."""

import argparse
import hashlib
import os
import re
import stat
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq

from aegis.detection import CHANNELS, STRIDE, Window, causal_windows, detect, rank
from aegis.ingestion import SCHEMA
from aegis.store import FoundationStore, ScopeDenied

LIMIT_MS = 70.0
SCALES = (1.0, 0.01, 1.0)
MAX_BYTES = 4 * 1024**2


def read_partition(root: Path, tenant: UUID, digest: str) -> list[dict]:
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("partition_integrity")
    directory = os.open(
        root / str(tenant), os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    )
    try:
        fd = os.open(
            digest + ".parquet",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory,
        )
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("partition_integrity")
            data = f.read(MAX_BYTES + 1)
    finally:
        os.close(directory)
    if len(data) > MAX_BYTES or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("partition_integrity")
    source = pq.ParquetFile(pa.BufferReader(data))
    if source.metadata.num_rows > 10000 or not source.schema_arrow.equals(SCHEMA):
        raise ValueError("partition_integrity")
    return source.read(use_threads=False).to_pylist()


def case_windows(
    store: FoundationStore, case_id: UUID, root: Path
) -> tuple[dict, list[Window]]:
    case = store.get_case(case_id)
    if case is None:
        raise ScopeDenied("scope_denied")
    snapshot = case["snapshot"]
    start = datetime.fromisoformat(snapshot["window_start"])
    end = datetime.fromisoformat(snapshot["window_end"])
    if end - start > timedelta(hours=1) or snapshot["service_count"] > 256:
        raise ValueError("replay_capacity")
    rows = read_partition(root, store.tenant_id(), case["partition_sha256"])
    return case, causal_windows(rows, start, end)


def replay(store: FoundationStore, case_id: UUID, root: Path) -> UUID | None:
    if not store.can_ingest():
        raise ScopeDenied("scope_denied")
    _, windows = case_windows(store, case_id, root)
    alerts = detect(windows, latency_limit=LIMIT_MS)
    if not alerts:
        return None
    alert = alerts[0]
    trigger = next(w for w in windows if w.cutoff == alert.start)
    latency = trigger.values[alert.service][0]
    if latency is None:
        raise ValueError("missing_trigger")
    return store.open_incident(
        case_id, alert.start, alert.service, latency, trigger.counts[alert.service][0]
    )


def describe(store: FoundationStore, incident: dict, root: Path) -> dict:
    case, windows = case_windows(store, incident["case_id"], root)
    alerts = detect(windows, latency_limit=LIMIT_MS)
    if not alerts or (alerts[0].start, alerts[0].service) != (
        incident["cutoff"],
        incident["service"],
    ):
        raise ValueError("trigger_mismatch")
    trigger = next(w for w in windows if w.cutoff == incident["cutoff"])
    service = incident["service"]
    if (trigger.values[service][0], trigger.counts[service][0]) != (
        incident["latency_ms"],
        incident["sample_count"],
    ):
        raise ValueError("trigger_mismatch")
    # Diagnose one stride later if available. A trigger in the first window
    # has no pre-trigger baseline, so every candidate abstains.
    diagnosis = next(
        (w for w in windows if w.cutoff == trigger.cutoff + STRIDE), trigger
    )
    reference = windows[0] if windows[0].cutoff < trigger.cutoff else None
    centers = (
        reference.values if reference else dict.fromkeys(diagnosis.values, (None,) * 3)
    )
    candidates = rank(diagnosis, centers, dict.fromkeys(diagnosis.values, SCALES))
    return {
        **incident,
        "threshold_ms": LIMIT_MS,
        "permitted_actions": [],
        "candidates": [asdict(item) for item in candidates],
        "coverage": diagnosis.counts,
        "evidence": {
            "observation_sha256": case["observation_sha256"],
            "availability_basis": case["snapshot"]["availability_basis"],
            "diagnosis_cutoff": diagnosis.cutoff,
            "reference_cutoff": reference.cutoff if reference else None,
            "channels": CHANNELS,
            "scales": SCALES,
            "values": diagnosis.values,
            "reference": centers,
        },
    }


def main() -> None:
    from aegis.lab import STATE, connections

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id", type=UUID)
    parser.add_argument("--tenant", choices=("a", "b"), required=True)
    args = parser.parse_args()
    store = FoundationStore(connections(STATE)[args.tenant + "_ingestor"])
    print(replay(store, args.case_id, STATE / "partitions") or "quiet")


if __name__ == "__main__":
    main()
