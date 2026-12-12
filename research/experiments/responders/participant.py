"""Standalone consented terminal. Copy only this file and the assigned tasks.json."""

import json
import os
import select
import sys
import time
from pathlib import Path

CAP = 180
REFS = {f"E{i}" for i in range(1, 7)}
LEADS = {"release", "dependency", "abstain"}
ACTIONS = {"compare", "inventory", "delivery", "rollback", "restart"}


def parse(text: str) -> dict:
    fields = text.split()
    refs = fields[2:]
    if (
        not refs
        or not set(refs) <= REFS
        or len(set(refs)) != len(refs)
        or fields[0] not in LEADS
        or fields[1] not in ACTIONS
    ):
        raise ValueError("invalid answer format")
    return {"lead": fields[0], "check": fields[1], "refs": sorted(refs)}


def _run(task: dict) -> dict:
    print("\nDecision task", task["id"])
    print(
        "Enter E1…E6 to review an observation or submit a candidate, check and evidence."
    )
    print("Candidate    release | dependency | abstain")
    print("Check        compare | inventory | delivery | rollback | restart")
    print("Example format only    dependency compare E1 E2 E4")
    print(
        "Enter done to keep a first answer. One correction is allowed. Enter stop to leave."
    )
    start = time.monotonic()
    for ref, detail in task["evidence"].items():
        print(ref, detail)
    print(task["extra"], flush=True)
    steps, invalid, answers = 0, 0, []
    timeout = False
    while len(answers) < 2:
        remaining = CAP - (time.monotonic() - start)
        if remaining <= 0 or not select.select([sys.stdin], [], [], remaining)[0]:
            timeout = True
            break
        line = sys.stdin.readline(256)
        elapsed = time.monotonic() - start
        if elapsed >= CAP:
            timeout = True
            break
        if not line or line.strip() == "stop":
            raise EOFError
        if answers and line.strip() == "done":
            break
        steps += 1
        if line.strip() in REFS:
            print(task["evidence"][line.strip()], flush=True)
            continue
        try:
            answers.append({**parse(line), "seconds": elapsed})
            print("Answer recorded.", flush=True)
        except ValueError:
            invalid += 1
            print("Use the listed candidate, check and reference codes.", flush=True)
    difficulty = input("Optional difficulty from 1 to 7. Press Enter to skip. ").strip()
    return {
        "steps": steps,
        "invalid": invalid,
        "answers": answers,
        "timeout": timeout,
        "difficulty": int(difficulty) if difficulty in tuple("1234567") else None,
    }


def append(directory: Path, record: dict, *, first=False):
    flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW
    if first:
        flags |= os.O_EXCL | os.O_CREAT
    with os.fdopen(os.open(directory / "responses.jsonl", flags, 0o600), "a") as out:
        out.write(json.dumps(record, allow_nan=False) + "\n")
        out.flush()
        os.fsync(out.fileno())


def collect(directory: Path):
    payload = json.loads((directory / "tasks.json").read_bytes())
    if payload["origin"] != "human":
        raise ValueError("automated schedule")
    print("Voluntary local study, three decisions, up to three minutes each.")
    print("We store coded answers, elapsed time, step counts and optional difficulty.")
    print(
        "Use no identifying details. Stop at any time and ask the coordinator to erase your data."
    )
    if input("Type CONSENT to participate. ") != "CONSENT":
        return
    append(directory, {"origin": "human", "consent": True}, first=True)
    for task in payload["tasks"]:
        append(directory, {"id": task["id"], **_run(task)})
    print("Session complete. Return your response file to the authorized coordinator.")


if __name__ == "__main__":
    try:
        collect(Path(__file__).resolve().parent)
    except (KeyboardInterrupt, EOFError):
        print("Stopped. You may request withdrawal of the saved records.")
