"""Validate an owner-registered telemetry artifact and publish its immutable partition."""

import hashlib
import json
import math
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_MANIFEST_BYTES = 16_384
MAX_ARTIFACT_BYTES = 1_048_576
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
StableID = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]
UTC_TEXT = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)$"
)
UNITS = {"latency": "ms", "error_rate": "ratio", "requests": "count"}


class IngestionError(ValueError):
    """Public reason code only. Raw source values must stay out of error paths."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class ClosedModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        allow_inf_nan=False,
        hide_input_in_errors=True,
    )


class ServiceMapping(ClosedModel):
    stream: StableID
    service: StableID


class Manifest(ClosedModel):
    schema_version: Literal["manifest.v1"]
    source_id: UUID
    resource_id: UUID
    external_case_id: StableID
    revision: Annotated[int, Field(ge=1, le=2**31 - 1)]
    source_sha256: Digest
    source_bytes: Annotated[int, Field(ge=1, le=MAX_ARTIFACT_BYTES)]
    source_uri: Annotated[
        str, Field(pattern=r"^fixture://owned/[a-z0-9][a-z0-9_.-]{0,63}$")
    ]
    publisher: Literal["AEGIS"]
    reviewer: Literal["automated-contract-check"]
    rights: Literal["owner-authored-internal"]
    purpose: Literal["development"]
    redistribution: Literal["disabled"]
    privacy: Literal["synthetic"]
    acquired_at: str
    clock: Literal["UTC"]
    availability_basis: Literal["simulated", "measured", "event_time_only"]
    window_start: str
    window_end: str
    interval_seconds: Annotated[int, Field(ge=1, le=86400)]
    transform: Literal["aegis.telemetry.v1"]
    service_map_revision: Annotated[int, Field(ge=1, le=2**31 - 1)]
    service_map: Annotated[
        tuple[ServiceMapping, ...], Field(min_length=1, max_length=256)
    ]


class Observation(ClosedModel):
    stream: StableID
    metric: Literal["latency", "error_rate", "requests"]
    unit: Annotated[str, Field(max_length=24)]
    event_time: str
    arrived_at: str | None
    value: float | None


class Telemetry(ClosedModel):
    schema_version: Literal["telemetry.v1"]
    observations: Annotated[list[Observation], Field(min_length=1, max_length=10000)]


def _reject_constant(_: str) -> None:
    raise ValueError


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def parse_closed[T: BaseModel](raw: bytes, model: type[T], cap: int, code: str) -> T:
    if type(raw) is not bytes or not 0 < len(raw) <= cap:
        raise IngestionError(code)
    try:
        # A structural pass rejects duplicate keys at every depth, non-UTF8 input
        # and nonstandard JSON constants. Strict JSON validation retains UUID types.
        json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
        return model.model_validate_json(raw, strict=True)
    except (ValueError, ValidationError, RecursionError):
        pass
    raise IngestionError(code)


def _utc(text: str) -> datetime:
    if UTC_TEXT.fullmatch(text):
        try:
            return datetime.fromisoformat(text).astimezone(UTC)
        except ValueError:
            pass
    raise IngestionError("invalid_timestamp")


def parse_manifest(raw: bytes) -> Manifest:
    m = parse_closed(raw, Manifest, MAX_MANIFEST_BYTES, "invalid_manifest")
    if not _utc(m.window_start) < _utc(m.window_end) <= _utc(m.acquired_at):
        raise IngestionError("invalid_timestamp")
    if len({s.stream for s in m.service_map}) != len(m.service_map) or len(
        {s.service for s in m.service_map}
    ) != len(m.service_map):
        raise IngestionError("ambiguous_mapping")
    return m


@dataclass(frozen=True)
class PreparedCase:
    tenant_id: UUID
    source_id: UUID
    resource_id: UUID
    external_case_id: str
    revision: int
    manifest_sha256: str
    source_sha256: str
    observation_sha256: str
    partition_sha256: str
    partition_path: str
    snapshot: dict[str, Any]
    manifest: dict[str, Any]


SCHEMA = pa.schema(
    [
        pa.field("service", pa.string(), nullable=False),
        pa.field("metric", pa.string(), nullable=False),
        pa.field("unit", pa.string(), nullable=False),
        pa.field("event_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("arrived_at", pa.timestamp("us", tz="UTC")),
        pa.field("value", pa.float64()),
        pa.field("is_missing", pa.bool_(), nullable=False),
        pa.field("is_zero", pa.bool_(), nullable=False),
    ]
)


def _canonical(data: Any) -> bytes:
    return json.dumps(
        data, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def _normalize(m: Manifest, telemetry: Telemetry):
    start, end, acquired = _utc(m.window_start), _utc(m.window_end), _utc(m.acquired_at)
    mapping = {entry.stream: entry.service for entry in m.service_map}
    previous: dict[tuple[str, str], datetime] = {}
    seen: set[tuple[str, str, datetime]] = set()
    rows: list[dict[str, Any]] = []
    groups: defaultdict[tuple[str, str], list[float | None]] = defaultdict(list)
    for obs in telemetry.observations:
        if obs.stream not in mapping:
            raise IngestionError("unmapped_stream")
        if obs.unit != UNITS[obs.metric]:
            raise IngestionError("invalid_unit")
        value = obs.value
        if value is not None and (
            not math.isfinite(value)
            or value < 0
            or (obs.unit == "ratio" and value > 1)
            or (obs.unit == "count" and (not value.is_integer() or value > 2**53 - 1))
        ):
            raise IngestionError("invalid_value")
        event = _utc(obs.event_time)
        arrival = _utc(obs.arrived_at) if obs.arrived_at is not None else None
        if not start <= event < end:
            raise IngestionError("invalid_timestamp")
        if (arrival is None) != (m.availability_basis == "event_time_only") or (
            arrival is not None and not event <= arrival <= acquired
        ):
            raise IngestionError("invalid_availability")
        service = mapping[obs.stream]
        key = service, obs.metric
        identity = service, obs.metric, event
        if identity in seen:
            raise IngestionError("duplicate_observation")
        seen.add(identity)
        if key in previous and event < previous[key]:
            raise IngestionError("nonmonotonic_timestamp")
        previous[key] = event
        groups[key].append(value)
        rows.append(
            {
                "service": service,
                "metric": obs.metric,
                "unit": obs.unit,
                "event_time": event,
                "arrived_at": arrival,
                "value": value,
                "is_missing": value is None,
                "is_zero": value == 0,
            }
        )
    if set(mapping.values()) != {key[0] for key in groups}:
        raise IngestionError("missing_required_stream")
    rows.sort(key=lambda row: (row["event_time"], row["service"], row["metric"]))
    hasher = hashlib.sha256()
    for row in rows:
        hasher.update(
            _canonical(
                {
                    **row,
                    "event_time": row["event_time"].isoformat(),
                    "arrived_at": row["arrived_at"].isoformat()
                    if row["arrived_at"]
                    else None,
                }
            )
            + b"\n"
        )
    channels = []
    for (service, metric), values in sorted(groups.items()):
        observed = {v for v in values if v is not None}
        channels.append(
            {
                "service": service,
                "metric": metric,
                "unit": UNITS[metric],
                "row_count": len(values),
                "missing_count": values.count(None),
                "constant": len(observed) == 1,
                "all_zero": observed == {0.0},
            }
        )
    snapshot = {
        "schema_version": "snapshot.v1",
        "row_count": len(rows),
        "service_count": len(mapping),
        "window_start": m.window_start,
        "window_end": m.window_end,
        "availability_basis": m.availability_basis,
        "channels": channels,
    }
    return pa.Table.from_pylist(rows, schema=SCHEMA), hasher.hexdigest(), snapshot


def _publish(root: Path, tenant: UUID, payload: bytes, digest: str) -> str:
    # Tenant UUID and file name originate from authenticated scope and generated bytes.
    # Exclusive link publishes only after fsync, including under concurrent replays.
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = root / str(tenant)
    directory.mkdir(mode=0o700, exist_ok=True)
    # Persist the directory entries even when retrying a partially completed import.
    for parent in (root.parent, root):
        parent_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    target = f"{digest}.parquet"
    staging = f".{uuid4().hex}.tmp"
    try:
        fd = os.open(
            staging,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=dir_fd,
        )
        try:
            with os.fdopen(fd, "wb") as part:
                part.write(payload)
                part.flush()
                os.fsync(part.fileno())
            try:
                os.link(
                    staging,
                    target,
                    src_dir_fd=dir_fd,
                    dst_dir_fd=dir_fd,
                    follow_symlinks=False,
                )
            except FileExistsError:
                pass
            with os.fdopen(
                os.open(
                    target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd
                ),
                "rb",
            ) as actual:
                if actual.read(len(payload) + 1) != payload:
                    raise OSError("partition_integrity")
            os.fsync(dir_fd)
        finally:
            os.unlink(staging, dir_fd=dir_fd)
    finally:
        os.close(dir_fd)
    return f"{tenant}/{target}"


def ingest_registered(
    manifest_bytes: bytes, artifact_bytes: bytes, *, store_root: Path, tenant_id: UUID
) -> PreparedCase:
    if not isinstance(tenant_id, UUID):
        raise IngestionError("invalid_scope")
    m = parse_manifest(manifest_bytes)
    if (
        type(artifact_bytes) is not bytes
        or len(artifact_bytes) != m.source_bytes
        or hashlib.sha256(artifact_bytes).hexdigest() != m.source_sha256
    ):
        raise IngestionError("source_integrity")
    telemetry = parse_closed(
        artifact_bytes, Telemetry, MAX_ARTIFACT_BYTES, "invalid_telemetry"
    )
    table, observation_digest, snapshot = _normalize(m, telemetry)
    sink = pa.BufferOutputStream()
    pq.write_table(
        table,
        sink,
        compression="zstd",
        version="2.6",
        use_dictionary=False,
        write_statistics=True,
    )
    payload = sink.getvalue().to_pybytes()
    restored = pq.read_table(pa.BufferReader(payload))
    if not restored.equals(table, check_metadata=True):
        raise OSError("partition_integrity")
    digest = hashlib.sha256(payload).hexdigest()
    path = _publish(store_root, tenant_id, payload, digest)
    return PreparedCase(
        tenant_id=tenant_id,
        source_id=m.source_id,
        resource_id=m.resource_id,
        external_case_id=m.external_case_id,
        revision=m.revision,
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        source_sha256=m.source_sha256,
        observation_sha256=observation_digest,
        partition_sha256=digest,
        partition_path=path,
        snapshot=snapshot,
        manifest=m.model_dump(mode="json"),
    )
