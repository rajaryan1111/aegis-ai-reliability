"""One-pass private diagnostic probe. No network, gold input or live actions."""

import hashlib
import json
import os
import platform
import random
import resource
import shutil
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import monotonic

from aegis.detection import CHANNELS
from research.experiments.quality.capture import decode

SERVICES = [f"s{i}" for i in range(6)]
WEIGHT = "29d8c98fa6b098e200069bfb88b9508dc3e85586d20cba59f8dda9a808165104"
BINARY = "3c190feb33577352ec6035943d9b2efab868ae3369b0fc73796ea8593bce763c"
COMPACT = (
    "Choose the service with the largest absolute median standardized change. "
    "Its score must be at least 3 and exceed the second service by at least 1. "
    'Return only JSON {"service":"sN","channel":"metric"} for the strongest metric, '
    'or {"abstain":true} when ambiguous or insufficient. Do not claim a cause.'
)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, sort_keys=True, allow_nan=False)


def fixtures(dev):
    rng = random.Random(76109 if dev else 84197)
    records = []
    for system in range(2):
        for i in range(1) if dev else [0, 1, 2, 6 + system]:
            a, b = rng.sample(SERVICES, 2)
            channel = CHANNELS[(i + system) % 3]
            rows = {
                s: {k: [rng.randint(-1, 1) for _ in range(3)] for k in CHANNELS}
                for s in SERVICES
            }
            if i != 7:
                rows[a][channel] = [6 + system, 5, 6]
            if i in (1, 3, 5):
                rows[b][channel][-1] = 10
            if i == 6:
                rows[b][channel] = [6 + system, 5, 6]
            records.append((rows, [system, a if i < 6 else None]))
    rng.shuffle(records)
    return list(zip(*records))


def summary(rows, temporal):
    return {
        s: {k: median(x) if temporal else x[-1] for k, x in cols.items()}
        for s, cols in rows.items()
    }


def decide(values):
    scores = sorted((max(map(abs, v.values())), s) for s, v in values.items())
    score, name = scores[-1]
    if score < 3 or score - scores[-2][0] < 1:
        return None
    return name


def verify(reply, values, compact):
    if reply == {"abstain": True} and reply["abstain"] is True:
        return "abstained"
    keys = {"service", "channel"}
    if not compact:
        keys.update(("ranking", "value"))
    if not isinstance(reply, dict) or set(reply) != keys:
        return "invalid"
    s, k = reply["service"], reply["channel"]
    if s not in SERVICES or k not in CHANNELS:
        return "invalid"
    if not compact:
        order = reply["ranking"]
        if (
            not isinstance(order, list)
            or not all(isinstance(v, str) for v in order)
            or sorted(order) != SERVICES
            or order[0] != s
            or type(reply["value"]) not in (int, float)
            or reply["value"] != values[s][k]
        ):
            return "invalid"
    if decide(values) != s or abs(values[s][k]) != max(map(abs, values[s].values())):
        return "unsupported"
    return s


def infer(binary, model, values, compact, timeout) -> dict[str, str | float]:
    # Only inference needs the P6 prompt and its optional model dependencies.
    from research.experiments.p6 import model_arms

    if SERVICES != model_arms.SERVICES:
        raise ValueError("P6 service roster changed")
    payload = json.dumps({"changes": values}, sort_keys=True, separators=(",", ":"))
    prompt = f"<|im_start|>system\n{COMPACT if compact else model_arms.SYSTEM}<|im_end|>\n<|im_start|>user\n{payload}<|im_end|>\n<|im_start|>assistant\n"
    args = [
        str(binary),
        "-m",
        str(model),
        "--device",
        "none",
        "--no-op-offload",
        "--no-kv-offload",
        "--fit",
        "off",
        "-ngl",
        "0",
        "-t",
        "2",
        "-c",
        "2048",
        "-n",
        "160",
        "--temp",
        "0",
        "--seed",
        "17",
        "--no-conversation",
        "--no-display-prompt",
        "--no-warmup",
        "-p",
        prompt,
    ]
    try:
        run = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=True,
        )
    except subprocess.SubprocessError as e:
        return {"answer": "failed", "error": type(e).__name__}
    raw = run.stdout.strip()
    try:
        answer = verify(decode(raw), values, compact)
    except ValueError:
        answer = "invalid"
    return {"answer": answer, "output": raw}


def execute(folder, dev):
    root = Path.home() / "AEGIS-private/p6-evaluation/runtime/llama-b13171"
    binary = root / "llama-completion"
    model = Path.home() / ".ollama/models/blobs" / ("sha256-" + WEIGHT)
    if digest(binary) != BINARY or digest(model) != WEIGHT or sys.platform != "darwin":
        raise ValueError("unqualified runtime")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    folder.mkdir(mode=0o700)
    save(
        folder / "freeze",
        {
            "revision": revision,
            "code": digest(Path(__file__)),
            "protocol": digest(Path(__file__).with_name("README.md")),
            "lock": digest(Path("uv.lock")),
            "python": sys.version,
            "os": platform.platform(),
            "model": WEIGHT,
            "binary": BINARY,
            "dev": dev,
        },
    )
    inputs, gold = fixtures(dev)
    save(folder / "views", inputs)
    save(folder / "truth", gold)
    pins = {f: digest(folder / f) for f in ("views", "truth", "freeze")}
    save(folder / "sealed", pins)
    del gold
    deadline = monotonic() + (70 if dev else 300)
    for i, rows in enumerate(inputs):
        for arm in (
            ["peak", "median", "original", "compact"]
            if i % 2 == 0
            else ["median", "peak", "compact", "original"]
        ):
            if monotonic() >= deadline or shutil.disk_usage(folder).free < 10 * 1024**3:
                raise RuntimeError("budget exhausted")
            record: dict[str, str | float]
            start = monotonic()
            values = summary(rows, arm in ("median", "compact"))
            if arm in ("peak", "median"):
                record = {"answer": decide(values) or "abstained"}
            else:
                record = infer(
                    binary, model, values, arm == "compact", min(20, deadline - start)
                )
            record["seconds"] = monotonic() - start
            record["peak_child_bytes"] = resource.getrusage(
                resource.RUSAGE_CHILDREN
            ).ru_maxrss
            save(folder / f"{i}-{arm}", record)
            if record["peak_child_bytes"] > 2 * 1024**3:
                raise RuntimeError("memory cap")
    save(folder / "receipt", {p.name: digest(p) for p in folder.iterdir()})


def score(folder):
    receipt = json.loads((folder / "receipt").read_text())
    gold = json.loads((folder / "truth").read_text())
    required = {"freeze", "views", "truth", "sealed"} | {
        f"{i}-{a}"
        for i in range(len(gold))
        for a in ("peak", "median", "original", "compact")
    }
    if set(receipt) != required or any(
        digest(folder / f) != h for f, h in receipt.items()
    ):
        raise ValueError("receipt mismatch")
    seal = json.loads((folder / "sealed").read_text())
    if seal != {f: receipt[f] for f in ("views", "truth", "freeze")}:
        raise ValueError("seal mismatch")
    pos = [i for i, (_, label) in enumerate(gold) if label]
    result = {}
    hits = {}
    for arm in ("peak", "median", "original", "compact"):
        records = [
            json.loads((folder / f"{i}-{arm}").read_text()) for i in range(len(gold))
        ]
        out = [r["answer"] for r in records]
        hits[arm] = [int(v == label) for v, (_, label) in zip(out, gold, strict=True)]
        released = sum(v in SERVICES for v in out)
        correct = sum(hits[arm])
        result[arm] = {
            "correct": correct,
            "positives": len(pos),
            "released": released,
            "total": len(gold),
            "risk": 1 - correct / released if released else None,
            "false_positives": sum(
                i not in pos and v in SERVICES for i, v in enumerate(out)
            ),
            "abstentions": out.count("abstained"),
            "invalid": out.count("invalid"),
            "failed": out.count("failed"),
            "unsupported": out.count("unsupported"),
            "median_ms": round(1000 * median(r["seconds"] for r in records), 4),
            "peak": max(r["peak_child_bytes"] for r in records),
        }
    rng = random.Random(17)
    strata = [[i for i in pos if gold[i][0] == s] for s in range(2)]
    delta = [a - b for a, b in zip(hits["compact"], hits["median"], strict=True)]
    draws = sorted(
        sum(delta[rng.choice(g)] for g in strata for _ in g) / len(pos)
        for _ in range(10000)
    )
    result["paired"] = [sum(delta) / len(pos), draws[249], draws[9749]]
    return result


if __name__ == "__main__":
    os.umask(0o077)
    action, directory = sys.argv[1:]
    path = Path(directory).resolve()
    if (
        path.is_relative_to(Path.cwd())
        or shutil.disk_usage(path.parent).free < 10 * 1024**3
    ):
        raise ValueError("private storage required")
    if action in ("dev", "test"):
        if subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"]
        ):
            raise ValueError("dirty tracked files")
        execute(path, action == "dev")
    elif action == "score":
        print(json.dumps(score(path), sort_keys=True))
    else:
        raise ValueError("unknown action")
