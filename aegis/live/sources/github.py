"""Pull only deployment records for one pinned repo / environment / service.

Choose the latest status available by the requested cutoff. Status timestamps are
observations of an outcome, never deployment exposure proof. Ignore provider URLs,
descriptions, commit messages, actor identities and unstructured payloads.
"""

import re
import time
from datetime import datetime

from .config import Config, label
from .transport import get

STATES = ("success", "error", "failure", "pending", "inactive", "in_progress", "queued")


def _timestamp(value: str) -> float:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value):
        raise ValueError("expected UTC")
    return datetime.fromisoformat(value).timestamp()


def _id(value: int) -> int:
    if type(value) is not int or not 0 < value < 2**53:
        raise ValueError("deployment ID")
    return value


def _records(records: list[dict], limit: int, env: str):
    if not isinstance(records, list) or len(records) > limit:
        raise ValueError("too many records")
    unique = {}
    for record in records:
        identity = _id(record["id"])
        if (
            record["environment"] != env
            or unique.setdefault(identity, record) != record
        ):
            raise ValueError("wrong scope or conflict")
    return unique


def query(config: Config, start: int, end: int) -> tuple[str, list[dict]]:
    if not config.github or not config.environment:
        return "missing", []
    deadline = time.monotonic() + 8
    path = f"/repos/{config.repository}/deployments"
    raw = get(
        config.github,
        path,
        {"environment": config.environment, "per_page": 100},
        config.github_token_file,
        deadline,
        github=True,
    )
    deployments = _records(raw, 100, config.environment)
    relevant = {}
    for identity, record in deployments.items():
        created = _timestamp(record["created_at"])
        # Allow a bounded lead-in for deployments that finish inside the window.
        if start - 600 <= created <= end:
            if not re.fullmatch("[0-9a-f]{40}", record["sha"]):
                raise ValueError("commit")
            relevant[identity] = (created, label(record["ref"]), record["sha"])
    if len(relevant) > 5:
        raise ValueError("too many active deployments")
    events = []
    for identity, (created, revision, sha) in relevant.items():
        raw = get(
            config.github,
            f"{path}/{identity}/statuses",
            {"per_page": 11},
            config.github_token_file,
            deadline,
            github=True,
        )
        statuses = _records(raw, 10, config.environment)
        available = []
        for status_id, status in statuses.items():
            stamp = _timestamp(status["created_at"])
            if status["state"] not in STATES or stamp < created:
                raise ValueError("invalid status")
            if stamp <= end:
                available.append((stamp, status_id, status["state"]))
        if not available:
            if created < start:
                continue
            return "missing", []
        stamp, status_id, state = max(available)
        if stamp < start:
            continue
        events.append(
            {
                "id": identity,
                "status_id": status_id,
                "sha": sha,
                "service": config.service,
                "revision": revision,
                "state": state,
                "time_s": stamp,
                "created_s": created,
                "environment": config.environment,
            }
        )
    events.sort(key=lambda row: (row["time_s"], row["id"]))
    return ("ok" if events else "missing"), events
