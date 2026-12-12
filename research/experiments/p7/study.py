"""Private, serial and resource-bounded P7 study launcher."""

import argparse
import hashlib
import json
import os
import platform
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

from research.experiments.p4.live_admission import create_file

ROOT = Path(__file__).resolve().parents[3]
GIB = 1024**3
STUDIES = ("temporal", "topology")


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def save(path, value):
    create_file(
        path,
        json.dumps(
            value, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode(),
    )


def load(path):
    return json.loads(path.read_bytes())


def check(path, pin):
    if digest(path) != pin:
        raise ValueError("evidence digest mismatch: " + path.name)


def inputs(study, kind):
    return study + "-" + kind + ".npz"


def prepare(dest):
    from importlib.metadata import version

    from research.experiments.p7.fixtures import generate

    dest.mkdir(mode=0o700)
    if git("status", "--porcelain"):
        raise ValueError("clean preregistration required")
    freeze = {
        "revision": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
        "lock": digest(ROOT / "uv.lock"),
        "python": sys.version,
        "packages": {k: version(k) for k in ("numpy", "torch", "scikit-learn")},
        "host": platform.platform(),
        "machine": platform.machine(),
    }
    save(dest / "freeze.json", freeze)
    for study in STUDIES:
        generate(study, dest)
    save(dest / "fixtures.json", {p.name: digest(p) for p in dest.glob("*.npz")})


def roster():
    from research.experiments.p7.design import TEMPORAL, TOPOLOGY

    return {"temporal": TEMPORAL, "topology": TOPOLOGY}


def worker(path, study, arm):
    import numpy as np
    import torch

    from research.experiments.p7.arms import temporal, topology
    from research.experiments.p7.design import SEEDS

    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    result = {}
    with np.load(path, allow_pickle=False) as data:
        for seed in SEEDS:
            torch.manual_seed(seed)
            result[str(seed)] = (temporal if study == "temporal" else topology)(
                data, arm, seed
            )
    print(
        json.dumps(
            {
                "seeds": result,
                "peak_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                * (1 if sys.platform == "darwin" else 1024),
            },
            allow_nan=False,
        )
    )


def bounded(dest, study, arm, deadline):
    prefix = study + "-" + arm
    start = time.monotonic()
    peak = 0
    minimum_disk = shutil.disk_usage(dest).free
    status = "completed"
    # Private file avoids pipe saturation while the parent monitors resources.
    with (
        (dest / (prefix + ".stdout")).open("xb") as output,
        (dest / (prefix + ".stderr")).open("xb") as errors,
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "research.experiments.p7.study",
                "worker",
                str(dest),
                study,
                arm,
            ],
            stdout=output,
            stderr=errors,
            env={
                **os.environ,
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "VECLIB_MAXIMUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
            },
        ) as process,
    ):
        try:
            while process.poll() is None:
                rss = subprocess.run(
                    ["ps", "-p", str(process.pid), "-o", "rss="],
                    check=False,
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                minimum_disk = min(minimum_disk, shutil.disk_usage(dest).free)
                if rss.isdecimal():
                    peak = max(peak, int(rss) * 1024)
                if (
                    time.monotonic() > min(deadline, start + 120)
                    or peak > 1.5 * GIB
                    or minimum_disk < 10 * GIB
                ):
                    status = "resource_stop"
                    break
                time.sleep(0.2)
        finally:
            if process.poll() is None:
                process.kill()
            rc = process.wait()
    record = {}
    if status == "completed" and rc == 0:
        record = load(dest / (prefix + ".stdout"))
        peak = max(peak, record.pop("peak_bytes"))
        if peak > 1.5 * GIB:
            record = {}
            status = "resource_stop"
    elif rc and status == "completed":
        status = "failed"
    return {
        **record,
        "status": status,
        "peak_bytes": peak,
        "wall_seconds": time.monotonic() - start,
        "minimum_free_disk": minimum_disk,
        "returncode": rc,
    }


def run(dest):
    pins = load(dest / "fixtures.json")
    freeze = load(dest / "freeze.json")
    if git("status", "--porcelain") or git("rev-parse", "HEAD") != freeze["revision"]:
        raise ValueError("use the clean frozen revision")
    for study in STUDIES:
        name = inputs(study, "inputs")
        check(dest / name, pins[name])
    save(
        dest / "started.json",
        {
            "freeze": digest(dest / "freeze.json"),
            "fixtures": digest(dest / "fixtures.json"),
        },
    )
    variants = roster()
    deadline = time.monotonic() + 720
    files = {}
    for study in STUDIES:
        for arm in variants[study]:
            if time.monotonic() >= deadline or shutil.disk_usage(dest).free < 10 * GIB:
                row = {
                    "status": "resource_stop",
                    "peak_bytes": 0,
                    "wall_seconds": 0,
                    "returncode": None,
                }
            else:
                row = bounded(dest, study, arm, deadline)
            name = f"{study}-{arm}.json"
            save(dest / name, row)
            files[name] = digest(dest / name)
    save(
        dest / "prediction-receipt.json",
        {"files": files, "started": digest(dest / "started.json")},
    )


def evaluate(dest):
    import numpy as np

    from research.experiments.p7.analysis import score

    receipt = load(dest / "prediction-receipt.json")
    check(dest / "started.json", receipt["started"])
    start = load(dest / "started.json")
    for file, key in (("freeze.json", "freeze"), ("fixtures.json", "fixtures")):
        check(dest / file, start[key])
    pins = load(dest / "fixtures.json")
    result = {}
    expected = {f"{study}-{a}.json" for study, arms in roster().items() for a in arms}
    if set(receipt["files"]) != expected:
        raise ValueError("incomplete variant roster")
    for file, pin in {**pins, **receipt["files"]}.items():
        check(dest / file, pin)
    for study, arms in roster().items():
        with np.load(dest / inputs(study, "gold"), allow_pickle=False) as gold:
            result[study] = score(
                study, gold, {a: load(dest / f"{study}-{a}.json") for a in arms}
            )
    return {
        "prediction_receipt": digest(dest / "prediction-receipt.json"),
        "studies": result,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=("prepare", "run", "worker", "score", "review"))
    p.add_argument("destination", type=Path)
    p.add_argument("selection", nargs="*")
    a = p.parse_args()
    dest = a.destination.resolve()
    if dest.is_relative_to(ROOT) or shutil.disk_usage(dest.parent).free < 10 * GIB:
        raise ValueError("private directory outside Git and disk reserve required")
    os.umask(0o077)
    if a.step == "prepare":
        prepare(dest)
    elif dest.stat().st_mode & 0o077:
        raise ValueError("owner-private directory required")
    elif a.step == "run":
        run(dest)
    elif a.step == "worker":
        study, arm = a.selection
        if arm not in roster()[study]:
            raise ValueError("unexpected variant")
        worker(dest / inputs(study, "inputs"), study, arm)
    elif a.step == "score":
        save(dest / "score.json", evaluate(dest))
    elif evaluate(dest) != load(dest / "score.json"):
        raise ValueError("sealed report did not reproduce")
    else:
        print("Sealed private report reproduced:", digest(dest / "score.json"))


if __name__ == "__main__":
    main()
