import numpy as np
import pytest

from aegis.benchmark import choose, outcomes


def test_fragmented_flags_match_once_and_count_misses():
    scores = np.zeros((2, 7, 1))
    truth = np.zeros_like(scores, dtype=bool)
    truth[:, 2:6] = True
    scores[0, [3, 5]] = 2
    result = outcomes(scores, truth, 1)
    assert result["hits"] == result["misses"] == result["false_alarms"] == 1
    assert result["delays_seconds"] == [30, None]
    assert result["event_precision"] == result["event_f1"] == 0.5
    assert result["point_recall"] == 0.25
    assert result["point_precision"] == 1
    assert result["point_f1"] == 0.4


def test_early_flag_delay_and_threshold_tie():
    scores = np.array([0, 1, 4, 4, 2, 0], dtype=float).reshape(1, 6, 1)
    truth = np.array([0, 0, 0, 1, 1, 0], dtype=bool).reshape(scores.shape)
    cutoff, result = choose(scores, truth)
    assert cutoff == 2
    assert result["delays_seconds"] == [15]
    assert result["false_alarms"] == 0
    assert outcomes(scores, truth, 4)["delays_seconds"] == [None]


def test_disjoint_truth_in_one_stream_is_outside_protocol():
    truth = np.array([0, 1, 0, 1], dtype=bool).reshape(1, 4, 1)
    with pytest.raises(ValueError, match="single"):
        outcomes(truth.astype(float), truth, 0)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_all_positive_tied_scores_are_an_admissible_event(dtype):
    scores = np.ones((1, 4, 1), dtype=dtype)
    truth = np.array([False, True, True, False]).reshape(scores.shape)
    cutoff, result = choose(scores, truth)
    assert np.isfinite(cutoff) and cutoff < 1
    assert result["hits"] == result["events"] == 1
    assert result["false_alarms"] == 0
    assert outcomes(scores, truth, cutoff) == result
