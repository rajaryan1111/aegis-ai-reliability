"""Evaluator access to controller truth is confined to post-decision grading."""

from datetime import datetime

from aegis.live.archive import Archive
from aegis.live.measures import MS
from research.experiments.controlled.run import CONDITIONS, digest, replay, size

EXPECTED = {
    "release": ("release", "checkout"),
    "coincidence": ("dependency", "inventory"),
    "delayed": ("abstain", None),
    "healthy": ("healthy", None),
    "downstream": ("dependency", "inventory"),
    "cascade": ("dependency", "inventory"),
    "single": ("service", "gateway"),
    "gradual": ("dependency", "inventory"),
    "missing": ("abstain", None),
    "noisy": ("healthy", None),
    "ambiguous": ("abstain", None),
    "unmarked": ("abstain", None),
}


def grade(name: str, packet: dict, chart: str) -> dict:
    outcome, target = EXPECTED[name]
    predicted = packet["outcome"]
    return {
        "name": name,
        "outcome": predicted,
        "correct": (predicted, packet["lead"]) == (outcome, target),
        "detection_correct": bool(packet["onset"]) == (outcome != "healthy"),
        "localized": packet["lead"] == target if target else None,
        "chart_hit": chart == target if target else None,
        "latest_hit": bool(packet["deployment"]) and target == "checkout"
        if target
        else None,
        "latest_wrong": bool(packet["deployment"]) and name != "release",
        "wrong_release": predicted == "release" and name != "release",
        "false_lead": outcome == "healthy" and packet["lead"] is not None,
        "abstained": predicted == "abstain",
    }


def evaluate(archive: Archive) -> dict:
    decisions = replay(archive)
    receipt = archive.read("receipt")
    plan = archive.read("plan")
    order = plan["order"]
    if (
        digest(plan) != receipt["plan_digest"]
        or sorted(order) != sorted(CONDITIONS)
        or len(decisions) != len(order) + 1
    ):
        raise ValueError("plan mismatch")
    rows = []
    recovered = False
    for packet, item in zip(decisions, receipt["items"], strict=True):
        name = order[item["case"] - 1]
        if item["version"] == 2:
            recovered = (
                name == "delayed"
                and packet["outcome"] == "release"
                and packet["received"] == 96
            )
            continue
        score = grade(name, packet, item["chart"])
        score["received"] = packet["received"]
        score["compute_ms"] = item["compute_ms"]
        if packet["onset"]:
            onset_ns = datetime.fromisoformat(packet["onset"]).timestamp() * 1e9
            score["detection_ms"] = (item["decision_ns"] - onset_ns) / MS
        rows.append(score)
    passed = (
        recovered
        and [r["name"] for r in rows] == order
        and all(
            r["correct"]
            and r["detection_correct"]
            and not r["wrong_release"]
            and not r["false_lead"]
            for r in rows
        )
    )
    return {
        "passed": passed,
        "recovered": recovered,
        "cases": rows,
        "first_signal_s": receipt["first_signal_s"],
        "resource": receipt["resource"],
        "bytes_before_grading": size(archive.directory),
    }
