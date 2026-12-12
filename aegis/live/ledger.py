"""Single-writer OTel admission. Only immutable, owner-signed cuts cross into replay."""

import hashlib
import hmac
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

from aegis.partitions import canonical, publish

SERVICES = ("gateway", "checkout", "inventory")
SOURCE = "owned-http/otel-server-v1"
CAP = 128 * 1024


def _clock(ns: int) -> bool:
    return (
        type(ns) is int and 1_600_000_000_000_000_000 <= ns < 4_102_444_800_000_000_000
    )


def _identifier(value: str, length: int) -> bool:
    return (
        type(value) is str
        and len(value) == length
        and re.fullmatch("[0-9a-f]+", value) is not None
        and int(value, 16) != 0
    )


@dataclass(frozen=True)
class Observation:
    service: str
    revision: str
    event_ns: int
    duration_ns: int
    error: bool
    trace: str
    span: str
    parent: str

    def validate(self, arrived_ns: int) -> None:
        if not (
            self.service in SERVICES
            and self.revision in ("v1", "v2")
            and (self.service == "checkout" or self.revision == "v1")
            and type(self.error) is bool
            and _clock(self.event_ns)
            and type(self.duration_ns) is int
            and 0 < self.duration_ns <= 5_000_000_000
            and _clock(arrived_ns)
            and self.event_ns + self.duration_ns <= arrived_ns
            and _identifier(self.trace, 32)
            and _identifier(self.span, 16)
            and (
                self.parent == ""
                if self.service == "gateway"
                else _identifier(self.parent, 16) and self.parent != self.span
            )
        ):
            raise ValueError("invalid_observation")


@dataclass(frozen=True)
class Entry:
    observation: Observation
    arrived_ns: int


@dataclass(frozen=True)
class Snapshot:
    boundary: int
    cutoff: int
    deployment: tuple[int, int] | None
    rows: tuple[Entry, ...]


class Ledger:
    """One run, one service chain. Time arguments allow deterministic offline rebuilds."""

    def __init__(self):
        self._rows: dict[tuple[str, str], Entry] = {}
        self._deployment: tuple[int, int] | None = None

    def add(self, observation: Observation, arrived_ns: int | None = None) -> bool:
        arrival = time.time_ns() if arrived_ns is None else arrived_ns
        observation.validate(arrival)
        identity = observation.trace, observation.span
        if prior := self._rows.get(identity):
            if prior.observation != observation:
                raise ValueError("conflicting_duplicate")
            return False
        if len(self._rows) >= 192:
            raise ValueError("case_capacity")
        self._rows[identity] = Entry(observation, arrival)
        return True

    def deploy(self, event_ns: int, arrived_ns: int | None = None) -> None:
        arrival = time.time_ns() if arrived_ns is None else arrived_ns
        if not _clock(event_ns) or not _clock(arrival) or event_ns > arrival:
            raise ValueError("invalid_change_clock")
        if self._deployment and self._deployment[0] != event_ns:
            raise ValueError("conflicting_change")
        if not self._deployment:
            self._deployment = (event_ns, arrival)

    def snapshot(self, boundary: int, cutoff: int) -> Snapshot:
        if not _clock(boundary) or not _clock(cutoff) or cutoff <= boundary:
            raise ValueError("invalid_cutoff")
        marker = self._deployment
        if marker and (marker[0] >= cutoff or marker[1] > cutoff):
            marker = None
        return Snapshot(
            boundary,
            cutoff,
            marker,
            tuple(
                entry
                for entry in self._rows.values()
                if entry.arrived_ns <= cutoff and entry.observation.event_ns < cutoff
            ),
        )


def signed(owner: UUID, key: bytes, data: dict) -> bytes:
    if not isinstance(owner, UUID) or len(key) != 32:
        raise ValueError("invalid_scope")
    body = canonical({"owner": str(owner), "source": SOURCE, "data": data})
    return hmac.digest(key, body, "sha256").hex().encode() + b"\n" + body


def verified(owner: UUID, key: bytes, payload: bytes) -> dict:
    mac, _, body = payload.partition(b"\n")
    if len(payload) > CAP or not hmac.compare_digest(
        mac, hmac.digest(key, body, "sha256").hex().encode()
    ):
        raise ValueError("signature")
    data = json.loads(body)["data"]
    if payload != signed(owner, key, data):
        raise ValueError("scope")
    return data


def save_snapshot(root: Path, owner: UUID, key: bytes, cut: Snapshot) -> str:
    payload = signed(owner, key, asdict(cut))
    if len(payload) > CAP:
        raise ValueError("capacity")
    digest = hashlib.sha256(payload).hexdigest()
    publish(root, owner, payload, digest, suffix="json")
    return digest


def read_private(path: Path, cap: int = CAP) -> bytes:
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        data = f.read(cap + 1)
        if len(data) > cap:
            raise ValueError("oversized_file")
        return data


def load_snapshot(root: Path, owner: UUID, key: bytes, digest: str) -> Snapshot:
    if not isinstance(owner, UUID) or not _identifier(digest, 64):
        raise ValueError("snapshot_identity")
    payload = read_private(root / str(owner) / f"{digest}.json")
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("partition_integrity")
    data = verified(owner, key, payload)
    book = Ledger()
    if data["deployment"] is not None:
        book.deploy(*data["deployment"])
    for row in data["rows"]:
        book.add(Observation(**row["observation"]), row["arrived_ns"])
    cut = book.snapshot(data["boundary"], data["cutoff"])
    if signed(owner, key, asdict(cut)) != payload:
        raise ValueError("invalid_cut")
    return cut
