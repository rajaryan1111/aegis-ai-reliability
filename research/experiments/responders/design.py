"""Coordinator only. Keep the key and allocation table outside participant workspaces."""

import hashlib
import secrets
from itertools import permutations
from pathlib import Path

from aegis.live.archive import write_private
from aegis.partitions import canonical

from .participant import LEADS, REFS

ARMS = ("raw", "statistical", "guided")


def _text(value: str) -> str:
    if (
        not isinstance(value, str)
        or not value.isprintable()
        or not 1 <= len(value) <= 600
    ):
        raise ValueError("invalid presentation text")
    return value


def _project(packet: dict, arm: str) -> dict:
    observations = [e for e in packet["evidence"] if e["ref"] in REFS]
    if (
        len(observations) != 6
        or {row["ref"] for row in observations} != REFS
        or packet["version"] != 1
        or packet["chart"] not in ("gateway", "checkout", "inventory")
        or any(type(packet[f]) is not int for f in ("received", "expected"))
        or not 0 <= packet["received"] <= packet["expected"] <= 192
    ):
        raise ValueError("expected six citations at the original cutoff")
    lines = [f"Received {packet['received']} of {packet['expected']} spans."]
    if arm == "statistical":
        lines.append("P2 statistical leader · " + packet["chart"])
    if arm == "guided":
        lines.extend([_text(packet["summary"]), _text(packet["confidence"])])
        lines.extend(_text(s) for s in packet["missing"][:8])
        for candidate in packet["candidates"][:3]:
            lines.extend([_text(candidate["support"]), _text(candidate["against"])])
        lines.append(_text(packet["next_step"]))
        lines.append(" ".join(ref for ref in packet["next_refs"] if ref in REFS))
    return {
        "id": secrets.token_hex(8),
        "extra": "\n".join(lines),
        "evidence": {row["ref"]: _text(row["detail"]) for row in observations},
    }


def prepare(
    packets: list[dict], key: dict[str, str], directory: Path, *, automated=False
):
    """Use only coordinator-verified first-cut packets and a separate controller key."""
    if (
        len(packets) != 3
        or len(key) != 3
        or set(key.values()) != LEADS
        or {packet["id"] for packet in packets} != set(key)
    ):
        raise ValueError("need three distinct matched cases")
    cases = packets.copy()
    rng = secrets.SystemRandom()
    rng.shuffle(cases)
    schedules = [(shift, order) for shift in range(3) for order in permutations(ARMS)]
    rng.shuffle(schedules)
    origin = "automated" if automated else "human"
    sessions = {}
    directory.mkdir(mode=0o700)
    for shift, order in schedules:
        session = secrets.token_hex(12)
        folder = directory / session
        folder.mkdir(mode=0o700)
        assignments, tasks = [], []
        for position, arm in enumerate(order):
            case = cases[(position + shift) % 3]
            task = _project(case, arm)
            tasks.append(task)
            assignments.append(
                {
                    "id": task["id"],
                    "arm": arm,
                    "case": case["id"],
                    "digest": hashlib.sha256(canonical(task)).hexdigest(),
                }
            )
        sessions[session] = assignments
        write_private(
            folder / "tasks.json", canonical({"origin": origin, "tasks": tasks})
        )
    write_private(
        directory / "control.json",
        canonical(
            {
                "origin": origin,
                "key": key,
                "inputs": hashlib.sha256(canonical(packets)).hexdigest(),
                "sessions": sessions,
            }
        ),
    )
