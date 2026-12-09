"""P1 owned-artifact domain acceptance. Database RLS is exercised separately."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

import pyarrow.parquet as pq
import pytest

from aegis import ingestion

OWNED = Path(__file__).resolve().parents[1] / "fixtures" / "owned"
TENANT = UUID("00000000-0000-4000-8000-000000000001")


def source_bytes():
    return (OWNED / "manifest.json").read_bytes(), (
        OWNED / "telemetry.json"
    ).read_bytes()


def altered(update_manifest=None, update_telemetry=None):
    m, t = (json.loads(x) for x in source_bytes())
    if update_telemetry:
        update_telemetry(t)
    body = json.dumps(t).encode()
    m.update(source_bytes=len(body), source_sha256=hashlib.sha256(body).hexdigest())
    if update_manifest:
        update_manifest(m)
    return json.dumps(m).encode(), body


def prepare(root, pair=None, tenant=TENANT):
    return ingestion.ingest_registered(
        *(pair or source_bytes()), store_root=root, tenant_id=tenant
    )


def test_p1_t01_publish_and_verify_replay_and_tenant_paths(tmp_path):
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(lambda _: prepare(tmp_path), range(2))
    assert a == b
    assert (
        a.tenant_id == TENANT
        and a.partition_path == f"{TENANT}/{a.partition_sha256}.parquet"
    )
    part = tmp_path / a.partition_path
    assert hashlib.sha256(part.read_bytes()).hexdigest() == a.partition_sha256
    assert a.manifest_sha256 == hashlib.sha256(source_bytes()[0]).hexdigest()
    assert pq.read_table(part).num_rows == a.snapshot["row_count"] == 48
    assert [p for p in part.parent.iterdir()] == [part]
    other = prepare(tmp_path, tenant=UUID(int=2))
    assert other.partition_path != a.partition_path
    assert other.observation_sha256 == a.observation_sha256
    part.write_bytes(b"corrupt")
    with pytest.raises(OSError, match="partition_integrity"):
        prepare(tmp_path)
    assert part.read_bytes() == b"corrupt"


def test_partition_publication_syncs_containing_directories_on_retry(
    tmp_path, monkeypatch
):
    root = tmp_path / "partitions"
    synced = []
    real_fsync = os.fsync

    def track_fsync(fd):
        real_fsync(fd)
        synced.append(os.fstat(fd).st_ino)

    monkeypatch.setattr(os, "fsync", track_fsync)
    for _ in range(2):
        synced.clear()
        case = prepare(root)
        partition = root / case.partition_path
        assert all(
            path.stat().st_ino in synced for path in (tmp_path, root, partition.parent)
        )


def test_p1_t02_zero_constant_missing_and_no_gold(tmp_path):
    case = prepare(tmp_path)
    table = pq.read_table(tmp_path / case.partition_path)
    assert set(table.column_names) == {
        "service",
        "metric",
        "unit",
        "event_time",
        "arrived_at",
        "value",
        "is_missing",
        "is_zero",
    }
    assert sum(table.column("is_missing").to_pylist()) == 1
    assert any(table.column("is_zero").to_pylist())
    channels = {(r["service"], r["metric"]): r for r in case.snapshot["channels"]}
    assert (
        channels["svc-01", "error_rate"]["constant"]
        and channels["svc-01", "error_rate"]["all_zero"]
    )
    assert (
        channels["svc-01", "requests"]["constant"]
        and not channels["svc-01", "requests"]["all_zero"]
    )
    assert channels["svc-01", "latency"]["missing_count"] == 1
    sealed = json.loads((OWNED.parent / "evaluation" / "labels.json").read_bytes())
    assert sealed["source_id"] == str(case.source_id)
    assert "onset" not in json.dumps(case.snapshot) and "fault" not in json.dumps(
        case.manifest
    )


@pytest.mark.parametrize(
    ("manifest_change", "data_change", "code"),
    [
        (
            None,
            lambda t: t["observations"][0].update(event_time="2026-12-01T00:00:00"),
            "invalid_timestamp",
        ),
        (
            None,
            lambda t: t["observations"][0].update(
                event_time="2026-12-01T00:00:00+05:30"
            ),
            "invalid_timestamp",
        ),
        (None, lambda t: t["observations"][0].update(unit="ns"), "invalid_unit"),
        (
            None,
            lambda t: t["observations"][0].update(stream="stream-99"),
            "unmapped_stream",
        ),
        (
            None,
            lambda t: t["observations"].append(dict(t["observations"][0])),
            "duplicate_observation",
        ),
        (
            None,
            lambda t: t["observations"][0].update(arrived_at=None),
            "invalid_availability",
        ),
        (None, lambda t: t["observations"][0].update(value=True), "invalid_telemetry"),
        (None, lambda t: t["observations"][0].update(value="41"), "invalid_telemetry"),
        (None, lambda t: t["observations"][1].update(value=1.1), "invalid_value"),
        (
            None,
            lambda t: t["observations"][0].update(fault="SYNTHETIC_PRIVATE_MARKER"),
            "invalid_telemetry",
        ),
        (
            lambda m: m["service_map"].append(dict(m["service_map"][0])),
            None,
            "ambiguous_mapping",
        ),
    ],
)
def test_invalid_input_fails_closed(tmp_path, manifest_change, data_change, code):
    with pytest.raises(ingestion.IngestionError) as err:
        prepare(tmp_path, altered(manifest_change, data_change))
    assert err.value.code == code and str(err.value) == code
    assert "SYNTHETIC_PRIVATE_MARKER" not in repr(err.value)
    assert not list(tmp_path.iterdir())


def test_hash_mismatch_and_early_strict_json_errors(tmp_path):
    manifest, body = source_bytes()
    with pytest.raises(ingestion.IngestionError, match="source_integrity"):
        prepare(tmp_path, (manifest, body + b" "))
    for malformed in (
        b'{"key":1,"key":2}',
        b'{"nested":{"key":1,"key":2}}',
        b'{"x":NaN}',
        b"\xff",
        b"\xff\xfe{\x00}\x00",
    ):
        with pytest.raises(ingestion.IngestionError, match="invalid_manifest"):
            ingestion.parse_manifest(malformed)


def test_archival_clock_has_no_invented_arrival(tmp_path):
    def remove_arrivals(data):
        for obs in data["observations"]:
            obs["arrived_at"] = None

    case = prepare(
        tmp_path,
        altered(
            lambda m: m.update(availability_basis="event_time_only"), remove_arrivals
        ),
    )
    assert case.snapshot["availability_basis"] == "event_time_only"
    table = pq.read_table(tmp_path / case.partition_path)
    assert table.column("arrived_at").null_count == table.num_rows
