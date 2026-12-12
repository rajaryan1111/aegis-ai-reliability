"""One bounded process-local workload, with real admission, timing and trace validation."""

import json
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from io import StringIO
from math import ceil

from research.experiments.hardening.load import measure, peak_bytes


def sample(rounds, interval, sink):
    with redirect_stderr(sink), ThreadPoolExecutor(max_workers=4) as pool:
        start = time.monotonic()
        times = []
        peaks = []
        for j in range(rounds):
            if interval:
                time.sleep(max(0, start + j * interval - time.monotonic()))
            for code, _, elapsed in pool.map(measure, range(j * 4, j * 4 + 4)):
                if code != 200:
                    raise ValueError(f"unexpected status {code}")
                times.append(elapsed)
            if j % 12 == 0:
                peaks.append(peak_bytes())
        wall = time.monotonic() - start
    sink.seek(0)
    traces = {json.loads(line)["request_id"] for line in sink}
    if len(traces) != len(times):
        raise RuntimeError("lost or duplicated traces")
    times.sort()
    return [
        round(len(times) / wall, 2),
        *(round(times[ceil(len(times) * q) - 1], 3) for q in (0.50, 0.95, 0.99)),
        peak_bytes(),
        peaks[-1] - peaks[len(peaks) // 2],
    ]


def bench(mode):
    # One fresh interpreter per burst, just like a new warm instance.
    if mode == "memory":
        return sample(36, 0, StringIO())
    with tempfile.TemporaryFile(mode="w+", buffering=1) as sink:
        if mode == "soak":
            return sample(91, 2, sink)
        if mode == "burst":
            return sample(36, 0, sink)
        raise ValueError("expected burst, memory or soak")


if __name__ == "__main__":
    print(json.dumps(bench(sys.argv[1])))
