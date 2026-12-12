"""Causal replay invariants for the separate arrival study."""

from copy import deepcopy

from research.experiments.resilience.arrival import assess


def stream():
    return {
        "edges": [],
        "lag": [[0] * 6 for _ in range(12)],
        "values": [[[0.0, 0.0, 0.0] for _ in range(6)] for _ in range(12)],
    }


def test_late_sample_cannot_rewrite_an_earlier_decision():
    v = stream()
    for t in (5, 7, 8, 10, 11):
        v["values"][t][0][0] = 6
    v["lag"][8][0] = 3
    before = assess(v, 10)
    v["values"][8][0][0] = -120
    v["values"][11][0][0] = 999
    assert assess(v, 10) == before


def test_fresh_evidence_survives_gaps_but_stale_spikes_expire():
    v = stream()
    for t in (6, 7, 8):
        v["values"][t][0][1] = -5
    for t in (9, 10, 11):
        v["values"][t][0] = [None] * 3
    assert assess(v, 11)[0][0] >= 3
    v["values"][8][0] = [None] * 3
    assert assess(v, 11)[0][0] == 0
    v["values"][11][0] = [90, 0, 0]
    assert assess(v, 11)[0][0] < 3


def test_conflicting_channels_veto_even_with_a_direct_edge():
    v = stream()
    v["edges"] = [[0, 1]]
    for t in range(4, 12):
        v["values"][t][0][0] = 5
    w = deepcopy(v)
    for t in range(6, 12):
        w["values"][t][1][1] = 7
    assert assess(w, 11)[1]
    assert not assess(v, 11)[1]


def test_no_unresolved_tie_is_released_even_at_maximum_confidence():
    from research.experiments.resilience.trial import release

    assert not release(
        {"arrival": [7, 6, 0, 0, 0, 0], "conflict": True}, [1.0] * 13, 0.5
    )["released"]
    assert not release(
        {"arrival": [6, 6, 0, 0, 0, 0], "conflict": False}, [1.0] * 13, 0.5
    )["released"]
