"""Append-only projection receipts scoped to a single configured source identity."""

from hashlib import sha256
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import (
    CAP,
    Snapshot,
    load_snapshot,
    read_private,
    save_snapshot,
    signed,
    verified,
)
from aegis.live.sources import Config
from aegis.live.workspace import project
from aegis.partitions import canonical

MAX_DECISIONS = 16


def digest(value) -> str:
    return sha256(canonical(value)).hexdigest()


def source_id(c: Config) -> str:
    return digest(
        [
            "sources/v1",
            c.prometheus,
            dict(c.services),
            c.github,
            c.repository,
            c.environment,
            c.service,
            c.grafana,
            c.step_s,
            c.fresh_s,
            c.prometheus_token_file,
            c.github_token_file,
        ]
    )


def _render(a: Archive, item: dict, history: list[dict]) -> dict:
    if len(history) >= MAX_DECISIONS:
        raise ValueError("history full")
    blob = read_private(a.directory / f"input-{item['seq']:02d}")
    if sha256(blob).hexdigest() != item["input"]:
        raise ValueError("input digest")
    data = verified(a.id, a.key, blob)
    snapshot = data["snapshot"]
    cut = load_snapshot(a.directory, a.id, a.key, snapshot) if snapshot else None
    return project(
        data["sources"],
        data["start"],
        data["end"],
        data["cutoff"],
        data["case"],
        data["version"],
        history,
        cut,
    )


def restore(a: Archive, scope: str | None = None, depth: int = 0) -> list[dict]:
    record = a.read("receipt")
    if (
        depth >= MAX_DECISIONS
        or record.get("schema") != "workspace/v1"
        or (scope is not None and scope != record["scope"])
    ):
        raise ValueError("incompatible source history")
    packets = []
    if previous := record["previous"]:
        parent = Archive.open(a.directory.parent, UUID(previous["id"]))
        if digest(parent.read("receipt")) != previous["digest"]:
            raise ValueError("altered parent receipt")
        packets = restore(parent, record["scope"], depth + 1)
    for item in record["items"]:
        packet = _render(a, item, packets)
        if digest(packet) != item["decision"]:
            raise ValueError("decision mismatch")
        packets.append(packet)
    return packets


class Session:
    def __init__(self, archive: Archive, scope: str, previous: Archive | None = None):
        self.archive = archive
        self.scope = scope
        self.previous = None
        self.items: list[dict] = []
        self.packets: list[dict] = []
        if previous:
            self.packets = restore(previous, scope)
            self.previous = {
                "id": str(previous.id),
                "digest": digest(previous.read("receipt")),
            }
            if len(self.packets) >= MAX_DECISIONS:
                raise ValueError("history full")

    def append(
        self,
        sources: dict,
        start: int,
        end: int,
        cutoff: int,
        case: int,
        version: int,
        cut: Snapshot | None = None,
    ):
        a = self.archive
        if len(self.packets) >= MAX_DECISIONS or (a.directory / "receipt").exists():
            raise ValueError("history closed")
        snapshot = save_snapshot(a.directory, a.id, a.key, cut) if cut else None
        data = {
            "sources": sources,
            "start": start,
            "end": end,
            "cutoff": cutoff,
            "case": case,
            "version": version,
            "snapshot": snapshot,
        }
        blob = signed(a.id, a.key, data)
        if len(blob) > CAP:
            raise ValueError("request a shorter window")
        seq = len(self.items) + 1
        write_private(a.directory / f"input-{seq:02d}", blob)
        item = {"seq": seq, "input": sha256(blob).hexdigest()}
        packet = _render(a, item, self.packets)
        item["decision"] = digest(packet)
        self.items.append(item)
        self.packets.append(packet)

    def seal(self):
        if not self.items:
            raise ValueError("no decisions")
        self.archive.write(
            "receipt",
            {
                "schema": "workspace/v1",
                "scope": self.scope,
                "previous": self.previous,
                "items": self.items,
            },
        )
        if restore(self.archive) != self.packets:
            raise ValueError("offline verification failed")
