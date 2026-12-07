"""Synthetic development design. Evaluator-only identity and fault assignment."""

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import product

from aegis.detection import CHANNELS, causal_windows


@dataclass(frozen=True)
class Scenario:
    system: str
    target: int
    channel: int
    start: datetime
    split: str
    seed: int


def design() -> list[Scenario]:
    cases = []
    rng = random.Random(17)
    for system in ("alpha", "beta"):
        groups = list(product(range(6), range(3)))
        rng.shuffle(groups)
        for i, (target, channel) in enumerate(groups):
            split = "train" if i < 10 else "validation" if i < 14 else "development"
            start = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=i * 20)
            cases.append(
                Scenario(system, target, channel, start, split, rng.getrandbits(64))
            )
    return cases


def simulate(case: Scenario):
    rng = random.Random(case.seed)
    rows = []
    for tick in range(32):
        event = case.start + timedelta(seconds=tick * 15)
        for index in range(6):
            values = [
                rng.gauss(40 if case.system == "alpha" else 43, 5),
                max(0, rng.gauss(0.02, 0.01)),
                round(rng.gauss(65, 6)),
            ]
            if index == case.target and 20 <= tick < 24:
                values[case.channel] += (45, 0.12, 45)[case.channel]
            for name, value in zip(CHANNELS, values, strict=True):
                rows.append(
                    {
                        "service": f"svc-{index}",
                        "metric": name,
                        "value": value,
                        "event_time": event,
                        "arrived_at": event + timedelta(seconds=1),
                    }
                )
    return causal_windows(rows, case.start, case.start + timedelta(minutes=8))
