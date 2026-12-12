"""Bounded, process-local WSGI workload. Never opens a socket."""

import json
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from time import perf_counter_ns, process_time

from research.experiments.hardening.study import peak_bytes
from research.experiments.p5.ui.api import replay


def measure(index: int) -> tuple[int, int, float]:
    case = ("checkout", "cart", "steady")[index % 3]
    step = index // 3 % 12 + 1
    env = {"REQUEST_METHOD": "GET", "QUERY_STRING": f"case={case}&step={step}"}
    status = []
    start = perf_counter_ns()
    body = b"".join(replay.app(env, lambda s, _: status.append(int(s[:3]))))
    elapsed = (perf_counter_ns() - start) / 1e6
    if status == [200] and json.loads(body)["step"] != step:
        raise ValueError("incorrect minute")
    return status[0], len(body), elapsed


def main() -> None:
    if replay.recent:
        raise RuntimeError("start in a fresh process")
    cpu = process_time()
    start = perf_counter_ns()
    with ThreadPoolExecutor(max_workers=4) as pool:
        samples = list(pool.map(measure, range(144)))
    wall = (perf_counter_ns() - start) / 1e9
    times = sorted(t for _, _, t in samples)
    result = {
        "requests": len(times),
        "errors": sum(s != 200 for s, _, _ in samples),
        "requests_per_second": round(len(times) / wall, 1),
        "latency_ms": {p: times[ceil(p * len(times) / 100) - 1] for p in (50, 95, 99)},
        "peak_bytes": peak_bytes(),
        "cpu_seconds": process_time() - cpu,
    }
    pressure = [measure(i)[0] for i in range(40)]
    print(json.dumps({**result, "additional_429": pressure.count(429)}))
    if result["errors"] or pressure != [200] * 36 + [429] * 4:
        raise RuntimeError("unexpected response distribution")


if __name__ == "__main__":
    main()
