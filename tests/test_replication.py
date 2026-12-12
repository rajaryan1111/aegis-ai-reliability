import pytest

from research.experiments.replication.infer import covered, decide


def test_union_disjoint_overlapping_and_identical():
    assert covered([(6, 11), (0, 7), (2, 4), (2, 4), (14, 17)]) == 14
    assert covered([]) == 0


def cut():
    rows = []
    for i in range(16):
        delay = 70 if i >= 8 and i % 2 else 0
        start = i * 100
        rev = "v2" if delay else "v1"
        rows.extend(
            [
                [i, "front", 0, -1, start, start + 6 + delay, "v1"],
                [i, "checkout", 1, 0, start + 1, start + 5 + delay, rev],
                [i, "store", 2, 1, start + 2, start + 3, "v1"],
            ]
        )
    return {"rows": rows, "switch": 800, "cutoff": 1800}


def test_reordering_and_missing_evidence():
    item = cut()
    assert decide(item)["outcome"] == "release"
    item["rows"].reverse()
    assert decide(item)["lead"] == "checkout"
    item["rows"].pop(0)
    assert decide(item)["outcome"] == "hold"


def test_future_or_extra_inputs_denied():
    item = cut()
    with pytest.raises(ValueError):
        decide({**item, "fault": "release"})
    with pytest.raises(ValueError):
        decide({**item, "cutoff": 900})
