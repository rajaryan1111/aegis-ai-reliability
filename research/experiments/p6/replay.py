"""Produce a passive replay of the owned fixture histories from pinned publications."""

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from research.experiments.p4.live_admission import create_file
from research.experiments.p5.guest_view import registration, snapshot

# These exact private publications were verified before P6. Only aggregate,
# fixed-vocabulary text is projected. No target, signature, grant or free text.
CASES = (
    (
        "viewer-recovery-utc-dec11",
        "b783eef1ec00339495a14b091fa6233e3ea3c0ed602771b83d6023f7111669c6",
        "Rejected recovery",
    ),
    (
        "viewer-resolved-dec12",
        "59021031c4b85857cdb7693de4b68faf6fd78ce0b09ddd1ba4d1ceb207f13b23",
        "Recoverable fault",
    ),
    (
        "viewer-compensated-dec12",
        "621eb511f5e8995be11a37d7ca746cb7e324fb21efa9e926fb4f49196e4120a4",
        "Persistent fault",
    ),
)
NONAPPLICATION = "164e803a50d6366e2371e57aecd695520410f3497afe09f793f369e0998a6b49"


def render(root):
    lines = [
        "# AEGIS · historical fixture replay",
        "",
        "This static record contains previously observed actions on owned, isolated fixtures.",
        "",
    ]
    totals = Counter()
    for folder, pin, title in CASES:
        directory = root / folder
        sha, rows = snapshot(directory, {**registration(directory), "sha256": pin})
        if sha != pin:
            raise ValueError("unexpected publication revision")
        lines.extend(
            [
                "## " + title,
                "",
                "| Action | Durable receipt | Observed outcome |",
                "|---|---|---|",
            ]
        )
        grants = {
            r["data"]["grant"]["proposal"]: r["data"]["grant"]
            for r in rows
            if r["event"] == "PROPOSED"
        }
        for row in rows:
            if row["event"] != "DISPATCH_INTENT":
                continue
            proposal = row["data"]["proposal"]
            action = {
                "set_demo_fault": "Recovery",
                "restore_demo_flag": "Compensation",
            }[grants[proposal]["operation"]]
            matched = [
                r["data"]["receipt"]
                for r in rows
                if r["event"] == "RECEIPT"
                and r["data"]["receipt"]["proposal"] == proposal
            ]
            outcomes = [
                r
                for r in rows
                if r["event"] in ("MANUAL", "RESOLVED")
                and r["data"]["proposal"] == proposal
            ]
            totals[action] += 1
            if not matched and not outcomes and pin == CASES[0][1]:
                report = (
                    root
                    / "recovery-utc-dec11"
                    / ("forensic-" + NONAPPLICATION + ".json")
                )
                if hashlib.sha256(report.read_bytes()).hexdigest() != NONAPPLICATION:
                    raise ValueError("nonapplication proof mismatch")
                label = "No effect (reconciled)"
            else:
                if len(matched) != 1 or len(outcomes) != 1:
                    raise ValueError("incomplete pinned trial")
                label = outcomes[0]["event"]
                if action == "Recovery" and label == "RESOLVED":
                    totals["healthy"] += 1
            lines.append(
                f"| {action} | {'Present' if matched else 'Absent'} | {label} |"
            )
        lines.append("")
    lines.extend(
        [
            (
                f"Independently healthy after recovery: {totals['healthy']} of {totals['Recovery']} attempted recoveries. "
                f"Separately authorized compensations: {totals['Compensation']}."
            ),
            "",
            (
                "The persistent fixture remained unhealthy after its original flag was restored. "
                "These observations describe the fixtures. Causal attribution would require matched no-action runs."
            ),
            "",
            (
                "Incremental paid inference and external service charges for these fixture actions: USD 0. "
                "Hardware, electricity and existing subscriptions are outside that cash-cost measure."
            ),
        ]
    )
    return ("\n".join(lines) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_trials", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    create_file(args.output, render(args.private_trials))
