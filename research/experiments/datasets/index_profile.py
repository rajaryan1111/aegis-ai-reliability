"""Check the 735 author-supplied RCAEval index records without loading telemetry."""

import argparse
import hashlib
import json
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode

MANIFEST = json.loads(Path(__file__).with_name("manifest.json").read_text())


def read_index(source):
    if source:
        import pandas as pd

        checksum = next(
            f["sha256"] for f in MANIFEST["hf_files"] if f["path"] == "cases.parquet"
        )
        if hashlib.sha256(source.read_bytes()).hexdigest() != checksum:
            raise ValueError("Wrong case-index revision")
        return pd.read_parquet(source).to_dict(orient="records")
    rows = []
    for offset in range(0, 735, 100):
        query = urlencode(
            {
                "dataset": MANIFEST["hf_repo"],
                "config": "cases",
                "split": "train",
                "offset": offset,
                "length": 100,
            }
        )
        with urllib.request.urlopen(
            "https://datasets-server.huggingface.co/rows?" + query, timeout=35
        ) as response:
            if response.headers.get("x-revision") != MANIFEST["hf_revision"]:
                raise ValueError(
                    "Dataset viewer revision changed. Read the pinned Parquet index instead."
                )
            page = json.loads(response.read(1_000_000))["rows"]
            if [entry["row_idx"] for entry in page] != list(
                range(offset, offset + len(page))
            ):
                raise ValueError("Viewer pagination changed")
            rows.extend(entry["row"] for entry in page)
    return rows


def summarize(rows):
    if len(rows) != 735:
        raise ValueError(f"Expected 735 index records, got {len(rows)}")
    group_counts = Counter(
        (r["dataset"], r["root_cause_service"], r["fault"]) for r in rows
    )
    systems = sorted({r["system"] for r in rows})
    overlaps = {}
    for system in systems:
        cases = sorted(
            (r for r in rows if r["system"] == system), key=lambda r: r["time_start"]
        )
        overlaps[system] = sum(
            r["time_start"] <= prev["time_end"]
            for i, r in enumerate(cases)
            for prev in cases[:i]
        )
    summary = {
        "records": len(rows),
        "null_index_cells": sum(v is None for r in rows for v in r.values()),
        "duplicate_case_ids": len(rows) - len({r["case"] for r in rows}),
        "duplicate_system_onsets": len(rows)
        - len({(r["system"], r["inject_time"]) for r in rows}),
        "case_name_label_disagreements": sum(
            r["case"]
            != f"{r['suite'].lower()}{r['system']}_{r['root_cause_service']}_{r['fault']}_{r['repetition']}"
            for r in rows
        ),
        "onset_outside_range": sum(
            not r["time_start"] <= r["inject_time"] <= r["time_end"] for r in rows
        ),
        "inconsistent_partition_counts": sum(
            r["normal_timesteps"] + r["faulty_timesteps"] != r["n_timesteps"]
            for r in rows
        ),
        "overlapping_time_range_pairs_by_system": overlaps,
        "repeated_dataset_service_fault_groups": sum(
            v > 1 for v in group_counts.values()
        ),
        "truth_sidecars": sum(r["has_root_cause_file"] for r in rows),
        "suites": {},
    }
    for dataset in sorted({r["dataset"] for r in rows}):
        group = [r for r in rows if r["dataset"] == dataset]
        summary["suites"][dataset] = {
            "cases": len(group),
            "logs": sum(r["has_logs"] for r in group),
            "traces": sum(r["has_traces"] for r in group),
            "faults": sorted({r["fault"] for r in group}),
            "metric_range": [
                min(r["n_metrics"] for r in group),
                max(r["n_metrics"] for r in group),
            ],
        }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parquet",
        type=Path,
        help="pinned cases.parquet, read by a compatible PyArrow",
    )
    print(
        json.dumps(
            summarize(read_index(parser.parse_args().parquet)), indent=2, sort_keys=True
        )
    )
