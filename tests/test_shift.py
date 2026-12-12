from copy import deepcopy

from research.experiments.stabilization.offset import adjust


def signals():
    return {
        "edges": [],
        "values": [[[1.7, 0.0, 0.0] for _ in range(6)] for _ in range(12)],
        "lag": [[0] * 6 for _ in range(12)],
    }


def test_baseline_correction_does_not_erase_later_common_failure():
    v = signals()
    for row in v["values"][5:]:
        for reading in row:
            reading[0] += 5
    original = deepcopy(v)
    out = adjust(v)
    assert original == v and out["values"][0][0][0] == 0
    assert out["values"][9][0][0] == 5


def test_no_sparse_or_late_reference_and_no_future_observation():
    v = signals()
    for i in range(4):
        v["lag"][i] = [12] * 6
    assert adjust(v) == v
    v = signals()
    for row in v["values"][:4]:
        for service in row[3:]:
            service[0] = None
    assert adjust(v) == v


def test_local_change_cannot_set_its_own_baseline():
    v = signals()
    for row in v["values"]:
        row[0][1] = 9
    assert adjust(v)["values"][11][0][1] == 9
