"""Separate the private preregistration, prediction and evaluator steps."""

import argparse
import json
import subprocess
from pathlib import Path

from research.experiments.p6.model_arms import CACHE, predict
from research.experiments.p6.private_mvp import prepare, save, sha
from research.experiments.p6.report import aggregate, pinned

FOLDER = Path(__file__).resolve().parent
ROOT = FOLDER.parents[2]


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def freeze(runtime, directory):
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("clean preregistration checkout required")
    if directory.is_relative_to(ROOT):
        raise ValueError("private study directory required")
    runtime_pin = "2aabc6be47f7287c30c734c6af2118a765b8e1db17bde84af3a34c134561d84b"
    if (
        sha((runtime / "llama-b13171.tar.gz").read_bytes()) != runtime_pin
        or sha((runtime / "fusion-cache.json").read_bytes()) != CACHE
    ):
        raise ValueError("input pin mismatch")
    from hashlib import file_digest

    weight = "29d8c98fa6b098e200069bfb88b9508dc3e85586d20cba59f8dda9a808165104"
    with (Path.home() / ".ollama/models/blobs" / ("sha256-" + weight)).open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != weight:
            raise ValueError("model mismatch")
    directory.mkdir(mode=0o700)
    save(
        directory / "freeze.json",
        {
            "revision": git("rev-parse", "HEAD"),
            "tree": git("rev-parse", "HEAD^{tree}"),
            "protocol": sha((FOLDER / "PRIVATE_PROTOCOL.md").read_bytes()),
            "runtime_archive": runtime_pin,
            "runtime_binary": sha(
                (runtime / "runtime/llama-b13171/llama-server").read_bytes()
            ),
            "gguf": weight,
            "cache": CACHE,
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=["freeze", "prepare", "predict", "score"])
    p.add_argument("runtime", type=Path)
    p.add_argument("study", type=Path)
    a = p.parse_args()
    directory = a.study.resolve()
    if a.step == "freeze":
        freeze(a.runtime, directory)
        return
    r = json.loads((directory / "freeze.json").read_bytes())
    if git("rev-parse", "HEAD") != r["revision"] or git("status", "--porcelain"):
        raise ValueError("use the clean frozen study revision")
    if a.step == "prepare":
        prepare(directory)
    elif a.step == "predict":
        fit = json.loads((directory / "fit.json").read_bytes())
        pinned(directory / "case-views.json", fit["case_view_sha256"])
        predict(directory, a.runtime)
    else:
        receipt = json.loads((directory / "prediction-receipt.json").read_bytes())
        predictions = pinned(directory / "predictions.json", receipt["sha256"])
        fit = json.loads((directory / "fit.json").read_bytes())
        design = pinned(directory / "sealed-gold.json", fit["design_sha256"])
        result = aggregate(design, predictions)
        result.pop(
            "records"
        )  # exact records are in the separately pinned prediction ledger
        result.update(
            freeze_sha256=sha((directory / "freeze.json").read_bytes()),
            predictions_sha256=receipt["sha256"],
        )
        save(directory / "score.json", result)


if __name__ == "__main__":
    main()
