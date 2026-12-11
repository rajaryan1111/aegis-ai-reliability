"""Separate, explicitly machine-judged MVP study. Never produces a human receipt."""

import argparse
import csv
import hashlib
import io
import json
import random
from itertools import product
from math import prod
from pathlib import Path
from uuid import UUID

from aegis.lab import STATE, connections
from aegis.store import FoundationStore
from research.experiments.p3 import evaluate_retrieval, freeze_grades
from research.experiments.p3.study_workflow import encoded, inputs


def permutation(number, count):
    indices = list(range(count))
    random.Random(202612110 + number).shuffle(indices)
    return indices


def ordered_votes(template, number, pairs, votes):
    indices = permutation(number, len(template))
    expected = [{"query": template[i][1], "passage": template[i][3]} for i in indices]
    if pairs != expected or not isinstance(votes, list) or len(votes) != len(indices):
        raise ValueError("changed_or_incomplete_packet")
    labels = [0] * len(indices)
    uncertain = set()
    for pos, (index, vote) in enumerate(zip(indices, votes, strict=True)):
        if (
            not isinstance(vote, dict)
            or type(vote.get("i")) is not int
            or vote["i"] != pos
            or type(vote.get("grade")) is not int
            or vote["grade"] not in (0, 1, 2)
            or type(vote.get("uncertain")) is not bool
            or not isinstance(vote.get("reason"), str)
            or not vote["reason"].strip()
        ):
            raise ValueError("invalid_vote")
        labels[index] = vote["grade"]
        if vote["uncertain"]:
            uncertain.add(index)
    return labels, uncertain


def freeze(directory, plan):
    template = freeze_grades.template_rows()
    ballots = []
    flagged = set()
    hashes = {}
    for number in range(1, 5):
        packet = number if number < 4 else 1
        raw = (directory / f"votes{number}.json").read_bytes()
        pairs = json.loads((directory / f"blind{packet}.json").read_bytes())
        ballot, uncertain = ordered_votes(template, packet, pairs, json.loads(raw))
        hashes[str(number)] = hashlib.sha256(raw).hexdigest()
        ballots.append(ballot)
        if number < 4:
            flagged.update(uncertain)
    triples = list(zip(*ballots[:3], strict=True))
    disputed = {i for i, values in enumerate(triples) if len(set(values)) > 1}
    flagged.update(disputed)
    median = [sorted(values)[1] for values in triples]
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(freeze_grades.HEADER)
    for row, grade in zip(template, median, strict=True):
        writer.writerow([*row[:-1], grade])
    data = output.getvalue().encode()
    freeze_grades.validated_rows(data, template)
    digest = hashlib.sha256(data).hexdigest()
    receipt = {
        "method": "ai-median-three-v1",
        "independent_human_validation": False,
        "study_inputs": plan,
        "votes_sha256": hashes,
        "grades_sha256": digest,
        "unanimous": len(template) - len(disputed),
        "flagged": sorted(flagged),
        "reassessment_changes": sum(median[i] != ballots[3][i] for i in flagged),
    }
    freeze_grades.publish_private(directory, digest + ".csv", data)
    freeze_grades.publish_private(directory, "ai-receipt.json", encoded(receipt))
    return receipt, ballots, median


def sensitivity(reports, ballots, median, flagged):
    template = freeze_grades.template_rows()
    alternatives = {f"judge{i + 1}": votes for i, votes in enumerate(ballots[:3])}
    reviewed = median.copy()
    choices = []
    for index in flagged:
        reviewed[index] = ballots[3][index]
        choices.append(sorted({votes[index] for votes in ballots}))
    alternatives["reassessed"] = reviewed
    if prod(map(len, choices)) > 4096:
        raise ValueError("sensitivity_budget_exceeded")
    for n, values in enumerate(product(*choices)):
        variant = median.copy()
        for i, value in zip(flagged, values, strict=True):
            variant[i] = value
        alternatives[f"variant{n}"] = variant
    scores = {}
    for name, labels in alternatives.items():
        grades = {}
        for row, grade in zip(template, labels, strict=True):
            grades.setdefault(row[0], {})[row[2]] = grade
        scores[name] = {}
        for arm, report in reports.items():
            values = evaluate_retrieval.metrics(grades, report["queries"])
            values.pop("counts")
            scores[name][arm] = values
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("encoder", type=Path)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    directory = args.directory
    with freeze_grades.external_directory(directory, private=True):
        if (directory / "study-inputs.json").exists():
            raise ValueError("separate_ai_directory_required")
    pinned = json.loads(args.manifest.read_bytes())
    incident = UUID(pinned["incident_id"])
    store = FoundationStore(connections(STATE)["a_reader"])
    plan = inputs(store, incident)
    if pinned != dict(plan, analysis_commit=pinned["analysis_commit"]):
        raise ValueError("registered_inputs_changed")
    receipt, ballots, median = freeze(directory, plan)
    timings = {}
    result = evaluate_retrieval.evaluate(
        store,
        incident,
        directory,
        receipt["grades_sha256"],
        compare=(args.encoder, args.snapshot),
        durations_ns=timings,
    )
    if plan != inputs(store, incident):
        raise ValueError("registered_inputs_changed")
    report = {
        "receipt": receipt,
        "comparison": result,
        "sensitivity": sensitivity(result["arms"], ballots, median, receipt["flagged"]),
    }
    freeze_grades.publish_private(directory, "ai-comparison.json", encoded(report))
    print(json.dumps({"result": result["result_sha256"], "timings_ns": timings}))


if __name__ == "__main__":
    main()
