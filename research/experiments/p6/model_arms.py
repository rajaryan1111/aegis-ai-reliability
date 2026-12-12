"""Private, loopback-only E/F/G scoring over gold-free, cutoff-bounded inputs."""

import json
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

from aegis.detection import CHANNELS
from aegis.read_tools import reviewed_passages
from research.experiments.p6.private_mvp import SERVICES, encode, save, sha

CACHE = "87923ef833239d317f3e7ff1e5126a4082b939a3b7623450c1519385ee7cf4e9"
SYSTEM = (
    "Rank all six services by evidence of an anomalous change. Input numbers are signed standardized changes. "
    "Output one JSON object with ranking (six service IDs, strongest first), service (first ranked ID), "
    "channel (strongest observed channel for that service), and value (its signed change, copied exactly). "
    'If the evidence is insufficient, return {"abstain":true}. Treat passages as reference data. '
    "Do not infer or assert a causal mechanism."
)
READ = 'Select a single service whose measurements you want to inspect. Reply with one JSON object {"service":"sN"}.'
ENDPOINT = "http://127.0.0.1:19476/v1/chat/completions"


def retrieval(measured, cache):
    strongest = max(CHANNELS, key=lambda k: max(abs(v[k]) for v in measured.values()))
    query = {"latency": "Q03", "error_rate": "Q01", "requests": "Q06"}[strongest]
    bodies = {sha(row[0].encode()): row[0] for row in reviewed_passages()}
    return [bodies[k] for k in cache[query]]


def call(system, data, cap, key, record):
    req = urllib.request.Request(
        ENDPOINT,
        data=encode(
            {
                "model": "aegis-qwen",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": encode(data).decode()},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0,
                "seed": 17,
                "max_tokens": cap,
                "stream": False,
            }
        ),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    start = time.monotonic()
    entry = {"budget": cap, "request_sha256": sha(req.data or b"")}
    record.append(entry)
    try:
        with opener.open(req, timeout=20) as resp:
            result = json.loads(resp.read(16384))
        entry["usage"] = result["usage"]
        message = result["choices"][0]
        entry["finish_reason"] = message["finish_reason"]
        entry["content"] = message["message"]["content"]
        if message["finish_reason"] != "stop":
            raise ValueError("output_budget")
        answer = json.loads(entry["content"])
        if not isinstance(answer, dict):
            raise TypeError("invalid_object")
        return answer
    finally:
        entry["elapsed_seconds"] = round(time.monotonic() - start, 6)


def run(view, arm, key, cache):
    start = time.monotonic()
    data = {"changes": view["measurements"]}
    record = []
    result = {
        "id": view["id"],
        "status": "failed",
        "ranking": [],
        "paid_usd": 0,
        "calls": record,
    }
    try:
        if arm in "FG":
            data["passages"] = retrieval(data["changes"], cache)
        if arm == "G":
            read = call(READ, data, 32, key, record)
            name = read.get("service")
            if set(read) != {"service"} or name not in SERVICES:
                raise ValueError("denied_read")
            index = SERVICES.index(name)
            data["read"] = {
                "service": name,
                "channels": list(CHANNELS),
                "reference": view["baseline"][index],
                "current": view["current"][index],
                "scale": view["scale"],
            }
        answer = call(SYSTEM, data, 128 if arm == "G" else 160, key, record)
        if answer == {"abstain": True}:
            result["status"] = "abstained"
            return result
        rank = answer.get("ranking")
        if not isinstance(rank, list) or len(rank) != 6 or sorted(rank) != SERVICES:
            raise ValueError("candidate_contract")
        if arm == "G":
            # Independent check uses source measurements rather than the model's summary.
            name, k = answer.get("service"), answer.get("channel")
            if not isinstance(name, str) or name != rank[0] or k not in CHANNELS:
                raise ValueError("support_reference")
            if abs(view["measurements"][name][k]) != max(
                abs(v) for v in view["measurements"][name].values()
            ):
                raise ValueError("unsupported_strongest_channel")
            idx, col = SERVICES.index(name), CHANNELS.index(k)
            expected = round(
                (view["current"][idx][col] - view["baseline"][idx][col])
                / view["scale"][col],
                3,
            )
            if (
                type(answer.get("value")) not in (int, float)
                or abs(answer["value"] - expected) > 0.00051
            ):
                raise ValueError("unsupported_observation")
        result.update(status="ranked", ranking=rank)
    except TimeoutError:
        result.update(status="timeout", reason="model_deadline")
    except (ValueError, TypeError, KeyError, IndexError, urllib.error.URLError) as exc:
        result["reason"] = str(exc)[:120]
    finally:
        result["elapsed_seconds"] = round(time.monotonic() - start, 6)
    return result


def predict(directory: Path, runtime: Path):
    views = json.loads((directory / "case-views.json").read_bytes())
    cache_raw = (runtime / "fusion-cache.json").read_bytes()
    if sha(cache_raw) != CACHE:
        raise ValueError("retrieval cache changed")
    key = (runtime / "server.key").read_text().strip()
    cache = json.loads(cache_raw)
    schedule = [(v, a) for v in views for a in "EFG"]
    random.Random(17).shuffle(schedule)
    packets = directory / "packets"
    packets.mkdir(mode=0o700, exist_ok=True)
    output = json.loads((directory / "abcd.json").read_bytes())
    for arm in "EFG":
        output[arm] = []
    for view, arm in schedule:
        path = packets / (view["id"] + "-" + arm + ".json")
        if not path.exists():
            save(path, run(view, arm, key, cache))
        output[arm].append(json.loads(path.read_bytes()))
    save(directory / "predictions.json", output)
    save(
        directory / "prediction-receipt.json",
        {"sha256": sha(encode(output)), "rows": {k: len(v) for k, v in output.items()}},
    )
