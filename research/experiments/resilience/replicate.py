"""Offline, site-disabled reproduction and alternate scoring. Does not import trial scoring."""

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RECEIPT = "77fd7b4738d21bdfdc868ff430050668b76306bb954b4ce2703d165370bdf828"
SCORE = "49ae8e63d26b15197061b50471be7fcd2f086f4235eb3f7b8c124b360c1f5af9"
ROOT = Path(__file__).resolve().parents[3]


def checked(path, pin):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError(f"hash mismatch for {path.name}")
    return json.loads(data)


def alternate(rows, labels, arm):
    results = {}
    ranks = []
    errors = []
    bins = [[] for _ in range(10)]
    issued = 0
    false = 0
    for row, label in zip(rows, labels, strict=True):
        pred = row[arm]
        target = label["target"]
        ranking = pred["ranking"]
        if sorted(ranking) != list(range(6)) or type(pred["released"]) is not bool:
            raise ValueError("invalid decision")
        pos = next((j for j, x in enumerate(ranking, 1) if x == target), 0)
        issued += int(pred["released"])
        if target is None:
            false += int(pred["released"])
            credit = pred["released"]
        else:
            ranks.append(pos if pred["released"] else 0)
            credit = pred["released"] and pos == 1
        family = label["family"]
        results[family] = results.get(family, 0) + int(credit)
        q = pred["confidence"]
        if q is not None:
            error = q - int(pos == 1)
            bins[min(9, int(q * 10))].append(error)
            errors.append(error**2)
    n = len(ranks)
    hits = ranks.count(1)
    return {
        "n": n,
        "correct": hits,
        "released": issued,
        "wrong": issued - hits,
        "false": false,
        "families": results,
        "recall": hits / n,
        "coverage": issued / len(rows),
        "control_rate": false / (len(rows) - n),
        "risk": 1 - hits / issued if issued else None,
        "precision": hits / issued if issued else None,
        "mrr": math.fsum(1 / r for r in ranks if r) / n,
        "top3": sum(ranks.count(i) for i in range(1, 4)) / n,
        "top5": 1 - (ranks.count(0) + ranks.count(6)) / n,
        "brier": math.fsum(errors) / len(rows) if errors else None,
        "ece": sum(abs(math.fsum(b)) for b in bins) / len(rows) if errors else None,
    }


def verify(root):
    files = checked(root / "receipt", RECEIPT)
    pins = checked(root / "sealed", files["sealed"])
    for name, pin in {**pins, **files}.items():
        checked(root / name, pin)
    report = checked(root / "score", SCORE)
    rows = checked(root / "predictions", files["predictions"])
    labels = checked(root / "test.truth", pins["test.truth"])
    for arm, expected in report["arms"].items():
        for k, v in alternate(rows, labels, arm).items():
            if isinstance(v, float):
                if not math.isclose(v, expected[k], abs_tol=1e-12):
                    raise ValueError((arm, k))
            elif v != expected[k]:
                raise ValueError((arm, k))
    print(
        "verified sealed inputs, fitted model, predictions, report and alternate metrics"
    )


def reproduce():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("requires CPython 3.12")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / "clean"
        for package, names in (
            ("hardening", "archive episodes ranking study"),
            ("resilience", "arrival streams trial"),
        ):
            rel = Path("research/experiments") / package
            (work / rel).mkdir(parents=True)
            for name in names.split():
                path = rel / (name + ".py")
                shutil.copyfile(ROOT / path, work / path)
        # Isolated invocation admits only the copied source tree and standard library.
        command = "import runpy,sys; sys.path.insert(0,'.'); runpy.run_module('research.experiments.resilience.trial',run_name='__main__')"
        out = Path(folder) / "private"
        subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", command, str(out)],
            cwd=work,
            env={"LC_ALL": "C"},
            check=True,
            timeout=240,
        )
        verify(out)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 2:
        verify(Path(sys.argv[1]))
    elif len(sys.argv) == 1:
        reproduce()
    else:
        raise SystemExit(
            "use no arguments for clean regeneration or one private results path"
        )
