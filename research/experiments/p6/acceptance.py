"""Verify the private v1 ledger and render its portfolio without running inference."""

import argparse
import json
import shutil
import statistics
import tempfile
from pathlib import Path

from research.experiments.p4.live_admission import create_file
from research.experiments.p6.private_mvp import encode, sha
from research.experiments.p6.replay import render
from research.experiments.p6.report import aggregate, pinned


def verify(study, replay, histories):
    def read(name):
        return json.loads((study / name).read_bytes())

    receipt, fit = read("prediction-receipt.json"), read("fit.json")
    predictions = pinned(study / "predictions.json", receipt["sha256"])
    design = pinned(study / "sealed-gold.json", fit["design_sha256"])
    pinned(study / "case-views.json", fit["case_view_sha256"])
    expected_counts = {arm: 48 if arm in "ABC" else 8 for arm in "ABCDEFG"}
    if (
        receipt["rows"] != expected_counts
        or {a: len(rows) for a, rows in predictions.items()} != expected_counts
    ):
        raise ValueError("incomplete v1 ledger")
    score = aggregate(design, predictions)
    del score["records"]
    score.update(
        freeze_sha256=sha((study / "freeze.json").read_bytes()),
        predictions_sha256=receipt["sha256"],
    )
    if encode(score) != (study / "score.json").read_bytes():
        raise ValueError("sealed score did not reproduce")
    if render(histories) != replay.read_bytes():
        raise ValueError("passive replay differs from the enrolled histories")

    cases = {c["id"]: c for c in design["diagnosis_cases"]}
    affected = {
        c["id"]: c for c in design["detector_streams"] if c["onset_ns"] is not None
    }
    detected = set()
    for r in predictions["A"]:
        stream = affected.get(r["id"])
        if stream and any(
            stream["onset_ns"] <= t <= stream["end_ns"] for t in r["alerts_ns"]
        ):
            detected.add(r["id"])
    prior = sum(c["truth"] == fit["prior_order"][0] for c in cases.values())
    lines = [
        "# Private AEGIS software evaluation",
        "",
        "Eight generated incidents across two synthetic service inventories. Six candidates each. Both inventories share one generator. The diagnosis cutoff used the supplied onset. This measures fixture behavior only.",
        f"Training-prior top-1: {prior}/{len(cases)}. Validation-selected baseline: {fit['selected']}.",
        "",
        "| Arm | Conditional top-1 | Static-detector-coupled top-1 | MRR | Outcomes |",
        "|---|---:|---:|---:|---|",
    ]
    for arm, result in score["diagnosis"]["arms"].items():
        hits = sum(
            row["ranking"][:1] == [case["truth"]]
            and f"{case['id']}-{case['truth']}" in detected
            for row in predictions[arm]
            for case in [cases[row["id"]]]
        )
        lines.append(
            f"| {arm} | {result['top1_hits']}/8 | {hits}/8 | {result['mrr']:.3f} | {result['outcomes']} |"
        )
    diagnosis = score["diagnosis"]
    lines.extend(
        [
            "",
            f"G minus D top-1, micro {diagnosis['micro_delta']}, macro {diagnosis['macro_delta']}, grouped bootstrap 95% interval {diagnosis['group_bootstrap_95pct_micro']}. By system: {diagnosis['per_system_delta']}. The interval resamples only these eight groups.",
            "",
            "| Detector | Detected / eligible | False alarms / normal service-hour | Event F1 | Point AP |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for arm, d in score["detectors"].items():
        lines.append(
            f"| {arm} | {d['detected_events']}/{d['events']} | {d['false_alarms_per_normal_service_hour']:.3f} | {d['event_f1']:.3f} | {d['point_average_precision']:.3f} |"
        )
    lines.extend(
        [
            "",
            "| Case | Arm | Outcome | Calls | Input tokens | Output tokens | Seconds |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )
    durations = []
    for arm in "EFG":
        for row in predictions[arm]:
            packet = read("packets/" + row["id"] + "-" + arm + ".json")
            if packet != row or not row["calls"]:
                raise ValueError("model call ledger mismatch")
            calls = row["calls"]
            if any("usage" not in call for call in calls):
                raise ValueError("unmeasured call in v1 acceptance evidence")
            inp = sum(c["usage"]["prompt_tokens"] for c in calls)
            out = sum(c["usage"]["completion_tokens"] for c in calls)
            durations.append(row["elapsed_seconds"])
            lines.append(
                f"| {row['id']} | {arm} | {row['status']} | {len(calls)} | {inp} | {out} | {row['elapsed_seconds']:.3f} |"
            )
    lines.extend(
        [
            "",
            f"Model-arm elapsed seconds, median {statistics.median(durations):.3f}, inclusive p95 {statistics.quantiles(durations, n=20, method='inclusive')[-1]:.3f}.",
            "All arms used zero incremental paid services. Hardware and electricity are outside this measure. There is no per-call energy or peak RSS measurement.",
            "Abstentions on eligible cases: "
            + ", ".join(
                f"{a} {diagnosis['arms'][a]['outcomes'].get('abstained', 0)}/8"
                for a in "EFG"
            )
            + ". Causal claim quality remains unevaluated.",
            "AI-assisted software review used the frozen ledger, scorer and original journal publications. Independent human validation, real-cohort admission and external release review remain open.",
            "",
            "## Passive replay of earlier owned fixture trials",
            "",
            replay.read_text(),
        ]
    )
    with tempfile.TemporaryDirectory(dir=study.parent) as tmp:
        restored = Path(tmp)
        for src in [
            study / name
            for name in (
                "freeze.json",
                "prediction-receipt.json",
                "predictions.json",
                "sealed-gold.json",
                "score.json",
            )
        ] + [replay]:
            dst = restored / src.name
            shutil.copyfile(src, dst)
            if sha(dst.read_bytes()) != sha(src.read_bytes()):
                raise ValueError("restore mismatch")
        if pinned(restored / "predictions.json", receipt["sha256"]) != predictions:
            raise ValueError("restored ledger differs")
    return ("\n".join(lines) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("study", "replay", "histories", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    create_file(args.output, verify(args.study, args.replay, args.histories))
