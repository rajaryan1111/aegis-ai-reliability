"""Evaluator-side index inventory. No telemetry access or final split assignment."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import pyarrow.parquet as pq

DATA = Path(__file__).resolve().parents[1] / "datasets"


def inventory(rows, explored):
    ids = [r["case"] for r in rows]
    if not rows or len(set(ids)) != len(ids) or not set(explored) <= set(ids):
        raise ValueError("duplicate or missing source identity")
    parent = {key: key for key in ids}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(left, right):
        parent[root(right)] = root(left)

    families = {}
    for r in rows:
        if r["time_start"] > r["time_end"]:
            raise ValueError("invalid source interval")
        family = tuple(r[k] for k in ("system", "suite", "root_cause_service", "fault"))
        union(families.setdefault(family, r["case"]), r["case"])
    ordered = sorted(rows, key=lambda r: (r["system"], r["time_start"], r["case"]))
    for _, system in groupby(ordered, key=lambda r: r["system"]):
        furthest, *remaining = system
        for r in remaining:
            if r["time_start"] <= furthest["time_end"]:
                union(furthest["case"], r["case"])
            if r["time_end"] > furthest["time_end"]:
                furthest = r
    excluded = {root(key) for key in explored}
    counts = defaultdict(Counter)
    groups = defaultdict(set)
    for r in rows:
        system = r["system"]
        group = root(r["case"])
        groups[system].add(group)
        counts[system]["indexed_records"] += 1
        counts[system]["development_linked_records"] += int(group in excluded)
    return {
        system: {
            **counts[system],
            "index_components": len(keys),
            "development_linked_components": len(keys & excluded),
            "remaining_candidate_components": len(keys - excluded),
        }
        for system, keys in sorted(groups.items())
    }


def summarize(path):
    manifest = json.loads((DATA / "manifest.json").read_bytes())
    (pin,) = [f for f in manifest["hf_files"] if f["path"] == "cases.parquet"]
    if (
        path.stat().st_size != pin["bytes"]
        or hashlib.sha256(path.read_bytes()).hexdigest() != pin["sha256"]
    ):
        raise ValueError("wrong source index")
    rows = pq.read_table(path).to_pylist()
    if len(rows) != 735:
        raise ValueError("unexpected source population")
    return {
        "index_sha256": pin["sha256"],
        "systems": inventory(rows, [s["case"] for s in manifest["samples"]]),
        "status": "index_only_pending_artifact_admission_and_content_deduplication",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    print(json.dumps(summarize(parser.parse_args().index), indent=2, sort_keys=True))
