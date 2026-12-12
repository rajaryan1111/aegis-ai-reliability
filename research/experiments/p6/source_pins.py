"""Resolve immutable metric artifact hashes from the pinned index without loading them."""

import argparse
import json
import re
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

import pyarrow.parquet as pq

from research.experiments.p6.cohort import DATA, summarize


def resolve(index):
    summarize(index)
    manifest = json.loads((DATA / "manifest.json").read_bytes())
    endpoint = f"https://huggingface.co/api/datasets/{manifest['hf_repo']}/paths-info/{manifest['hf_revision']}"
    paths = [
        r["case"] + "/metrics.parquet"
        for r in pq.read_table(index, columns=["case"]).to_pylist()
    ]
    entries = {}
    for start in range(0, len(paths), 64):
        batch = paths[start : start + 64]
        payload = urlencode([("paths", p) for p in batch]).encode()
        with urllib.request.urlopen(endpoint, data=payload, timeout=30) as reply:
            page = json.loads(reply.read(512_000))
        if not isinstance(page, list) or sorted(r["path"] for r in page) != sorted(
            batch
        ):
            raise ValueError("missing, duplicate or unexpected source path")
        for r in page:
            lfs = r["lfs"]
            if (
                r["type"] != "file"
                or not re.fullmatch("[0-9a-f]{64}", lfs["oid"])
                or not 0 < r["size"] == lfs["size"]
            ):
                raise ValueError("missing source digest or length")
            entries[r["path"]] = {"bytes": r["size"], "sha256": lfs["oid"]}
    known = {f["path"]: f for f in manifest["hf_files"]}
    for path, pin in entries.items():
        if path in known and any(known[path][k] != v for k, v in pin.items()):
            raise ValueError("published pin disagrees with registered sample")
    return {
        "repo": manifest["hf_repo"],
        "revision": manifest["hf_revision"],
        "files": entries,
    }


if __name__ == "__main__":
    from research.experiments.p4.live_admission import create_file

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("index", type=Path)
    p.add_argument("private_output", type=Path)
    args = p.parse_args()
    create_file(
        args.private_output, json.dumps(resolve(args.index), sort_keys=True).encode()
    )
