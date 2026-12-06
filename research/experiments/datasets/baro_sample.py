"""Run two digest-pinned upstream BARO source modules on the three admitted cases."""

import argparse
import hashlib
import importlib
import json
import sys
import tempfile
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

PIN = "3c3e25f3f50a511beb777117b63ead4acb8fdf5a"
SOURCES = {
    "RCAEval/e2e/baro.py": "cb2bfa7a3ce6753dd6a7c86ef6fb951e1b6975bf0e04a07297a7b469fe2efc63",
    "RCAEval/io/time_series.py": "4f61b167ff1b469c670639df77c6200ffcd24ac44ac968383d6ada681996565c",
}


def stage_audited_modules(source, scratch):
    for name, digest in SOURCES.items():
        contents = (source / name).read_bytes()
        if hashlib.sha256(contents).hexdigest() != digest:
            raise ValueError(f"Unexpected upstream source digest: {name}")
        destination = scratch / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(contents)
        (destination.parent / "__init__.py").touch()
    (scratch / "RCAEval" / "__init__.py").touch()


def measure(sample, root, baro):
    inputs = {}
    for member in sample["members"]:
        path = root / member["member"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != member["sha256"]:
            raise ValueError(f"Unexpected input digest: {member['member']}")
        inputs[path.suffix] = path
    onset = int(inputs[".txt"].read_text())
    if onset != sample["inject_time"]:
        raise ValueError("Onset sidecar and index disagree")
    # Mirror main.py's metric-only, default-length case preparation. Service/fault
    # labels do not enter this frame. The benchmark supplies the onset explicitly.
    frame = pd.read_csv(inputs[".csv"]).drop(columns=["time.1"], errors="ignore")
    frame = frame.loc[:, ~frame.columns.str.endswith("_latency-50")]
    frame = frame.replace([np.inf, -np.inf], np.nan).ffill().fillna(0)
    before = frame.loc[frame["time"] < onset].tail(600)
    after = frame.loc[frame["time"] >= onset].head(600)
    window = pd.concat([before, after], ignore_index=True)
    window = window.rename(
        columns={c: c.removesuffix("-90") for c in window if c.endswith("_latency-90")}
    )
    if len(before) != 600 or len(after) != 600 or window.columns.has_duplicates:
        raise ValueError("Window size or column uniqueness failed")
    suite = inputs[".csv"].relative_to(root).parts[0].lower()
    with warnings.catch_warnings(record=True) as messages:
        warnings.simplefilter("default")
        output = baro(
            window,
            inject_time=onset,
            dataset=suite,
            anomalies=None,
            dk_select_useful=False,
        )
    ranks = output["ranks"]
    if (
        not ranks
        or len(set(ranks)) != len(ranks)
        or not np.isfinite(list(output["scores"].values())).all()
    ):
        raise ValueError("BARO produced invalid or duplicate ranks")
    # Upstream service-level scorer collapses '-db' then keeps the first occurrence.
    services = list(
        dict.fromkeys(name.split("_", 1)[0].replace("-db", "") for name in ranks)
    )
    gold = sample["service"]
    return {
        "metric_file": inputs[".csv"].name,
        "pre_rows": len(before),
        "post_rows": len(after),
        "ranked_metrics": len(ranks),
        "ranked_services": len(services),
        "gold_service_rank": services.index(gold) + 1 if gold in services else None,
        "metric_ranking_sha256": hashlib.sha256(
            json.dumps(ranks, separators=(",", ":")).encode()
        ).hexdigest(),
        "warnings": dict(Counter(message.category.__name__ for message in messages)),
    }


def run(root, source):
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text())
    with tempfile.TemporaryDirectory() as directory, warnings.catch_warnings():
        # Isolate these modules from the full distribution's optional method imports.
        scratch = Path(directory).resolve()
        stage_audited_modules(source, scratch)
        sys.path.insert(0, str(scratch))
        try:
            module = importlib.import_module("RCAEval.e2e.baro")
            if (
                not module.__file__
                or Path(module.__file__).resolve() != scratch / "RCAEval/e2e/baro.py"
            ):
                raise ValueError("An unrelated RCAEval installation was already loaded")
            cases = {
                case["case"]: measure(case, root, module.baro)
                for case in manifest["samples"]
            }
        finally:
            sys.path.pop(0)
    return {"upstream_commit": PIN, "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("upstream_source_root", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.data_root, args.upstream_source_root), indent=2, sort_keys=True
        )
    )
