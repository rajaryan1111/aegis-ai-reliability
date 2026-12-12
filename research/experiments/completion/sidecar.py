"""Paired offline read. Receives only admitted traces and measured wait durations."""

import json
import math
import sys
from pathlib import Path
from statistics import median

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from research.experiments.replication.infer import decide


def assess(observed, waits):
    times: dict[str, dict[int, float]] = {}
    before = decide(observed, local_times=times)
    if waits is not None and (
        len(waits) != 16
        or any(
            type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in waits
        )
    ):
        raise ValueError("invalid wait measurement")
    after = before.copy()
    if waits is None or sum(v >= 10 for v in waits[8:]) >= 6:
        after.update(
            lead=None,
            outcome="hold",
            tier="hold",
            reason="wait evidence absent or elevated",
        )
    elif before["complete"] and before["outcome"] == "quiet":
        sustained = []
        for service, values in times.items():
            ref = median(values[i] for i in range(8))
            if sum(values[i] - ref >= 10 for i in range(8, 16)) >= 6:
                sustained.append(service)
        if len(sustained) == 1:
            after.update(
                detected=True,
                lead=sustained[0],
                outcome="service",
                tier="limited",
                reason="sustained small excess",
            )
        elif sustained:
            after.update(
                detected=True,
                lead=None,
                outcome="hold",
                tier="hold",
                reason="competing small signals",
            )
    return before, after


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(assess(**json.loads(line))), flush=True)
