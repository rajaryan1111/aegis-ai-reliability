"""Read-only review of a stopped guest. No database, runner or signing key."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from research.experiments.p4 import live_approval as live
from research.experiments.p4 import observer_attestation as observer
from research.experiments.p4.live_admission import SCOPE, digest, private_read
from research.experiments.p5.guest_view import journal, private_directory


def review(directory: Path, checkpoint: str, registration: str):
    private_directory(directory)
    private_directory(directory / "evidence")
    raw = private_read(directory / "guest.json")
    if digest(raw) != registration:
        raise ValueError("registration mismatch")
    config = json.loads(raw)
    scope = {k: config[k] for k in SCOPE}
    rows = journal(private_read(directory / "audit.jsonl"), scope, checkpoint)

    def events(name):
        return [r["data"] for r in rows if r["event"] == name]

    def proposal(pid):
        (record,) = [d for d in events("PROPOSED") if d["grant"]["proposal"] == pid]
        return record

    for row in rows:
        data = row["data"]
        for w in data.get("windows", []):
            live.check_window_evidence(directory, w)
        if "window" in data:
            live.check_window_evidence(directory, data["window"])
    live.verify_observer_history(
        SimpleNamespace(config=config, directory=directory),
        SimpleNamespace(rows=rows, events=events, proposal=proposal),
    )
    result = []
    receipts = {}
    for row in rows:
        if row["event"] not in ("RESOLVED", "MANUAL"):
            continue
        verdict = row["data"]
        pid = verdict["proposal"]
        data = proposal(pid)
        grant = data["grant"]
        (receipt,) = [
            d["receipt"] for d in events("RECEIPT") if d["receipt"]["proposal"] == pid
        ]
        if (
            pid in receipts
            or receipt["digest"] != observer.digest(grant)
            or receipt["generation"] != grant["generation"] + 1
            or receipt["applied"] != grant["desired"]
            or not grant["approved_at"]
            <= receipt["applied_at"]
            < grant["expires_epoch"]
        ):
            raise ValueError("receipt conflict")
        parent = grant["parent"]
        if parent and (
            parent not in receipts
            or observer.digest(receipts[parent]) != grant["parent_receipt_sha256"]
        ):
            raise ValueError("unlinked compensation")
        lifecycle = [
            (r["event"], r["data"])
            for r in rows[: row["seq"] - 1]
            if r["data"].get("proposal") == pid
            and r["event"] in ("APPROVED", "DISPATCH_INTENT")
        ]
        if [k for k, _ in lifecycle] != ["APPROVED", "DISPATCH_INTENT"] or any(
            d["digest"] != receipt["digest"] for _, d in lifecycle
        ):
            raise ValueError("unbound consent or dispatch")
        (baseline,) = events("BASELINE")
        history = list(baseline["windows"])
        # Renewed proposals retain the first five minutes but bind a newer symptom.
        source = proposal(parent) if parent else data
        latest = source["windows"][-1]
        if latest != history[-1]:
            history.append(latest)
        history.append(lifecycle[0][1]["window"])
        history.extend(
            r["data"]["window"]
            for r in rows[: row["seq"] - 1]
            if r["event"] == "HEALTH_WINDOW" and r["data"]["proposal"] == pid
        )
        original = proposal(parent)["grant"] if parent else grant
        event, reason, selected = observer.evaluate(
            grant, receipt, original, history, row["at_ns"]
        )
        if (event, reason, selected) != (
            row["event"],
            verdict["reason"],
            verdict["windows"],
        ):
            raise ValueError("independent verdict disagreement")
        receipts[pid] = receipt
        result.append(
            {
                "operation": grant["operation"],
                "verdict": event,
                "reason": reason,
                "observed_minutes": len(selected),
                "errors": [w["errors"] for w in selected],
                "receipt_digest": observer.digest(receipt),
                "terminal_event": row["hash"],
            }
        )
    if (
        not result
        or len(result) != len(events("DISPATCH_INTENT"))
        or len(result) != len(events("RECEIPT"))
    ):
        raise ValueError("incomplete trial")
    return {
        "mode": "historical observer verification only",
        "events": len(rows),
        "actions": result,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("journal_sha256")
    parser.add_argument("guest_sha256")
    args = parser.parse_args()
    print(json.dumps(review(args.directory, args.journal_sha256, args.guest_sha256)))
