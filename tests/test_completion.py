import pytest

from research.experiments.completion.sidecar import assess


def sample(change=0):
    rows = []
    for i in range(16):
        start = i * 100
        end = start + 5 + (change if i >= 8 else 0)
        rows.extend(
            [
                [i, "front", 0, -1, start, end + 2, "v1"],
                [
                    i,
                    "checkout",
                    1,
                    0,
                    start + 1,
                    end + 1,
                    "v2" if i >= 8 and i % 2 else "v1",
                ],
                [i, "pricing", 2, 1, start + 2, end, "v1"],
            ]
        )
    return {"rows": rows, "switch": 795, "cutoff": 1600}


def test_weak_requires_persistence_and_wait_observability():
    original, extra = assess(sample(12), [0] * 16)
    assert original["outcome"] == "quiet" and extra["lead"] == "pricing"
    assert assess(sample(35), [0] * 8 + [30] * 8)[1]["outcome"] == "hold"
    assert assess(sample(35), None)[1]["lead"] is None
    assert assess(sample(), [0] * 16)[1]["outcome"] == "quiet"
    with pytest.raises(ValueError):
        assess(sample(), [-1] * 16)
    with pytest.raises(ValueError):
        assess({**sample(), "cutoff": 1400}, [0] * 16)
