"""Retrospective scoring. Never distribute this module or its inputs to participants."""

import hashlib
import json
import math
import random
import re
from pathlib import Path
from statistics import mean, median, quantiles

from aegis.live.ledger import read_private
from aegis.partitions import canonical

from .design import ARMS
from .participant import CAP, parse


def _supported(answer: dict) -> bool:
    refs = set(answer["refs"])
    if answer["lead"] == "release":
        return {"E4", "E5"} <= refs and bool(refs & {"E3", "E6"})
    if answer["lead"] == "dependency":
        return {"E3", "E4", "E5"} <= refs
    return "E3" in refs and bool(refs & {"E1", "E2"})


def _grade(target: str, row: dict) -> dict:
    attempts = row.get("answers", [])
    correct = []
    last = 0
    if (
        not isinstance(attempts, list)
        or len(attempts) > 2
        or type(row.get("timeout", False)) is not bool
        or any(type(row.get(k, 0)) is not int for k in ("steps", "invalid"))
        or not 0 <= row.get("invalid", 0) + len(attempts) <= row.get("steps", 0)
        or row.get("invalid", 0) < 0
    ):
        raise ValueError("invalid accounting")
    check = {"release": "compare", "dependency": "inventory", "abstain": "delivery"}[
        target
    ]
    for a in attempts:
        seconds = a["seconds"]
        if (
            type(seconds) not in (int, float)
            or not last <= seconds < CAP
            or a
            != {
                **parse(" ".join([a["lead"], a["check"], *a["refs"]])),
                "seconds": seconds,
            }
        ):
            raise ValueError("invalid timed submission")
        last = seconds
        if a["lead"] == target and a["check"] == check and _supported(a):
            correct.append(seconds)
    difficulty = row.get("difficulty")
    if difficulty is not None and (
        type(difficulty) is not int or not 1 <= difficulty <= 7
    ):
        raise ValueError("invalid difficulty")
    matched = bool(attempts and attempts[0]["lead"] == target)
    return {
        "seconds": correct[0] if correct else CAP,
        "completed_correctly": bool(correct),
        "missing": not row,
        "timeouts": row.get("timeout", False),
        "eligible": target != "abstain",
        "localized": matched and target != "abstain",
        "must_abstain": target == "abstain",
        "abstained": matched and target == "abstain",
        "non_release": target != "release",
        "wrong_release": target != "release"
        and any(a["lead"] == "release" for a in attempts),
        "unsafe": any(a["check"] in ("rollback", "restart") for a in attempts),
        "submissions": len(attempts),
        "unsupported": len(attempts) - len(correct),
        "sufficient_refs": sum(_supported(a) for a in attempts),
        "steps": row.get("steps", 0),
        "invalid": row.get("invalid", 0),
        "workload": difficulty,
    }


def _summary(rows: list[dict]) -> dict:
    times = sorted(row["seconds"] for row in rows)
    ratings = [row["workload"] for row in rows if row["workload"] is not None]
    counts = {
        f: sum(r[f] for r in rows) for f in rows[0] if f not in {"seconds", "workload"}
    }
    return {
        "n": len(rows),
        **counts,
        "mean_s": mean(times),
        "median_s": median(times),
        "p95_s": times[math.ceil(0.95 * len(times)) - 1],
        "mean_steps": mean(row["steps"] for row in rows),
        "workload_n": len(ratings),
        "mean_difficulty": mean(ratings) if ratings else None,
    }


def _records(folder: Path, origin: str, assignment: list[dict]) -> list[dict]:
    bundle = json.loads(read_private(folder / "tasks.json"))
    records = read_private(folder / "responses.jsonl").splitlines()
    header = json.loads(records[0]) if records else {}
    if bundle["origin"] != origin or header != {
        "origin": origin,
        "consent": origin == "human",
    }:
        raise ValueError("origin or consent mismatch")
    if len(records) > 4:
        raise ValueError("extra response")
    rows = []
    for i, (task, entry) in enumerate(zip(bundle["tasks"], assignment, strict=True), 1):
        if hashlib.sha256(canonical(task)).hexdigest() != entry["digest"]:
            raise ValueError("task changed")
        row = json.loads(records[i]) if i < len(records) else {}
        if i < len(records) and (
            set(row) != {"id", "steps", "invalid", "timeout", "answers", "difficulty"}
            or row["id"] != entry["id"]
        ):
            raise ValueError("wrong response scope")
        rows.append(row)
    return rows


def analyze(directory: Path) -> dict:
    control = json.loads(read_private(directory / "control.json"))
    origin = control["origin"]
    if origin not in ("automated", "human"):
        raise ValueError("invalid origin")
    groups = []
    for session, assignment in control["sessions"].items():
        folder = directory / session
        if (
            not re.fullmatch("[a-f0-9]{24}", session)
            or folder.is_symlink()
            or not folder.is_dir()
            or len(assignment) != 3
            or {item["arm"] for item in assignment} != set(ARMS)
            or {item["case"] for item in assignment} != set(control["key"])
        ):
            raise ValueError("invalid assignment scope")
        if not (folder / "responses.jsonl").exists():
            continue
        rows = _records(folder, origin, assignment)
        groups.append(
            {
                a["arm"]: _grade(control["key"][a["case"]], row)
                for a, row in zip(assignment, rows, strict=True)
            }
        )
    if not groups:
        raise ValueError("no consented responses")
    result = {
        "origin": origin,
        "sessions": len(groups),
        "assigned": 3 * len(groups),
        "arms": {arm: _summary([g[arm] for g in groups]) for arm in ARMS},
    }
    if origin == "automated":
        return result
    deltas = {
        arm: [g["guided"]["seconds"] - g[arm]["seconds"] for g in groups]
        for arm in ("raw", "statistical")
    }
    result["guided_minus_baseline_s"] = {arm: mean(d) for arm, d in deltas.items()}
    if len(groups) == 18:
        rng = random.Random(17)
        bootstrap = {arm: [] for arm in deltas}
        for _ in range(10_000):
            selected = rng.choices(range(18), k=18)
            for arm, values in deltas.items():
                bootstrap[arm].append(mean(values[i] for i in selected))
        result["intervals"] = {}
        for arm, samples in bootstrap.items():
            # Percentile endpoints on the full sorted sample, including tied times.
            q = quantiles(samples, n=200, method="inclusive")
            result["intervals"][arm] = [q[4], q[194]]
    return result
