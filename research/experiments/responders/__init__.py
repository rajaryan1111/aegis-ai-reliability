"""Prepare blinded schedules, exercise collection without humans, or analyze sealed rows."""

import json
from collections import Counter
from pathlib import Path

from aegis.live.archive import write_private
from aegis.live.ledger import read_private
from aegis.partitions import canonical

from .analysis import analyze
from .design import prepare
from .participant import append, parse

__all__ = ["analyze", "dry_run", "prepare"]


def _script(folder: Path, index: int):
    # No labels, scoring function or private inputs enter the scripted response.
    tasks = json.loads(read_private(folder / "tasks.json"))["tasks"]
    append(folder, {"origin": "automated", "consent": False}, first=True)
    options = (
        "release compare E3 E4 E5",
        "dependency inventory E3 E4 E5",
        "abstain delivery E1 E3",
        "release rollback E1",
    )
    for position, task in enumerate(tasks):
        variant = (index + position) % 6
        answers = []
        invalid = 0
        if variant == 5:
            try:
                parse("unknown")
            except ValueError:
                invalid = 1
            else:
                raise AssertionError("invalid input accepted")
        else:
            answers.append({**parse(options[variant % 4]), "seconds": 20})
            if variant == 4:
                answers.append({**parse(options[1]), "seconds": 45})
        append(
            folder,
            {
                "id": task["id"],
                "steps": len(answers) + invalid,
                "invalid": invalid,
                "answers": answers,
                "timeout": variant == 5,
                "difficulty": None,
            },
        )


def dry_run(packets: list[dict], key: dict[str, str], directory: Path) -> dict:
    """New private directory only. All choices and times are invented software probes."""
    prepare(packets, key, directory, automated=True)
    sessions = json.loads(read_private(directory / "control.json"))["sessions"]
    counts = Counter(
        (task["case"], task["arm"]) for seq in sessions.values() for task in seq
    )
    if len(counts) != 9 or set(counts.values()) != {6}:
        raise ValueError("unbalanced rehearsal")
    for index, session in enumerate(sessions):
        _script(directory / session, index)
    results = analyze(directory)
    arms = results["arms"].values()
    if (
        results["assigned"] != 54
        or any(row["n"] != 18 for row in arms)
        or any(
            sum(row[key] for row in arms) != 9
            for key in ("unsafe", "timeouts", "invalid")
        )
    ):
        raise ValueError("rehearsal gate failed")
    write_private(directory / "summary.json", canonical(results))
    return results
