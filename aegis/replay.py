"""Bounded, local replay of a tenant's registered latency fixture."""

import argparse
import hashlib
import json
import os
import re
import stat
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid5

import pyarrow as pa
import pyarrow.parquet as pq

from aegis.detection import (
    CHANNELS,
    STRIDE,
    Window,
    archival_windows,
    causal_windows,
    detect,
    rank,
)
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


class ReplayClockMismatch(ValueError):
    """The requested replay mode conflicts with the registered availability clock."""


class InsufficientCoverage(ValueError):
    """A negative verdict needs observed latency for each service at each cut."""


def observed_latency_windows(windows: list[Window]) -> int:
    return sum(counts[0] > 0 for w in windows for counts in w.counts.values())


def _require_current_case(store: FoundationStore, case: dict) -> None:
    if store.get_case(case["case_id"]) != case:
        raise ScopeDenied("scope_denied")


def case_windows(
    store: FoundationStore, case_id: UUID, root: Path, *, event_time_only: bool = False
) -> tuple[dict, list[Window]]:
    case = store.get_case(case_id)
    if case is None:
        raise ScopeDenied("scope_denied")
    snapshot = case["snapshot"]
    basis = snapshot.get("availability_basis")
    if basis == "event_time_only" and not event_time_only:
        raise ReplayClockMismatch("archival_replay_required")
    if event_time_only and basis != "event_time_only":
        raise ReplayClockMismatch("event_time_only_case_required")
    if basis not in ("event_time_only", "simulated", "measured"):
        raise ValueError("unknown_availability_basis")
    start = datetime.fromisoformat(snapshot["window_start"])
    end = datetime.fromisoformat(snapshot["window_end"])
    if end - start > timedelta(hours=1) or snapshot["service_count"] > 256:
        raise ValueError("replay_capacity")
    rows = read_partition(root, store.tenant_id(), case["partition_sha256"])
    project = archival_windows if event_time_only else causal_windows
    return case, project(rows, start, end)


def archival_replay(store: FoundationStore, case_id: UUID, root: Path) -> dict:
    case, windows = case_windows(store, case_id, root, event_time_only=True)
    alerts = detect(windows, latency_limit=LIMIT_MS)
    result = {
        "case_id": str(case_id),
        "availability_basis": "event_time_only",
        "observation_sha256": case["observation_sha256"],
        "latency_limit_ms": LIMIT_MS,
        "windows": len(windows),
        "observed_latency_service_windows": observed_latency_windows(windows),
        "breaches": [
            {
                "service_ref": str(uuid5(case_id, alert.service)),
                "window_end": alert.start.isoformat(),
            }
            for alert in alerts
        ],
    }
    _require_current_case(store, case)
    return result


def replay(store: FoundationStore, case_id: UUID, root: Path) -> UUID | None:
    if not store.can_ingest():
        raise ScopeDenied("scope_denied")
    case, windows = case_windows(store, case_id, root)
    alerts = detect(windows, latency_limit=LIMIT_MS)
    if not alerts:
        observed = observed_latency_windows(windows)
        expected = len(windows) * case["snapshot"]["service_count"]
        _require_current_case(store, case)
        if not observed or observed != expected:
            raise InsufficientCoverage(
                f"Insufficient latency coverage: {observed}/{expected} service windows observed."
            )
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
    parser.add_argument(
        "--event-time-only",
        action="store_true",
        help="Read an archive with no recorded arrivals",
    )
    args = parser.parse_args()
    root = STATE / "partitions"
    role = "_reader" if args.event_time_only else "_ingestor"
    store = FoundationStore(connections(STATE)[args.tenant + role])
    try:
        if args.event_time_only:
            print(json.dumps(archival_replay(store, args.case_id, root)))
        else:
            print(replay(store, args.case_id, root) or "quiet")
    except InsufficientCoverage as exc:
        parser.exit(2, f"{exc}\n")
    except ReplayClockMismatch:
        if args.event_time_only:
            parser.exit(
                2,
                "Archival replay requires a case registered with event_time_only availability.\n",
            )
        parser.exit(
            2,
            "Archive has no arrival clock. Use --event-time-only for read-only replay.\n",
        )


if __name__ == "__main__":
    main()
