"""Contract and leakage checks on disposable invented records only."""

import numpy as np
import pytest
import torch

from research.experiments.p7.analysis import contrast, score
from research.experiments.p7.arms import NodeRanker, Temporal, labels, scaling
from research.experiments.p7.design import TEMPORAL
from research.experiments.p7.fixtures import graph_view
from research.experiments.p7.study import check


@pytest.mark.parametrize("arm", TEMPORAL[3:])
def test_detector_has_one_prediction_per_latest_sample(arm):
    m = Temporal(arm)
    x = torch.randn(5, 4, 3)
    assert m(x).shape == (5, 3)
    assert sum(p.numel() for p in m.parameters()) <= 1024


def test_causal_normal_scaling_and_labels():
    x = np.zeros((2, 29, 6, 3), dtype=np.float32)
    x[:, 17:] = 10000
    center, scale = scaling(x)
    assert np.array_equal(center, np.zeros(3)) and (scale > 0).all()
    y = labels([4, 1])
    assert y.sum() == 8 and y[0, 14:18, 4].all() and y[1, 14:18, 1].all()


def test_graph_ablation_preserves_degree_and_masked_relabeling():
    g, s = graph_view(np.random.default_rng(42), True)
    assert not np.array_equal(g, s)
    for axis in (0, 1):
        assert np.array_equal(np.sort(g.sum(axis)), np.sort(s.sum(axis)))
    model = NodeRanker()
    f = torch.randn(2, 6, 3)
    edges = torch.from_numpy(g).expand(2, -1, -1)
    idx = [2, 4, 3, 5, 0, 1]
    assert torch.allclose(
        model(f, edges)[:, idx], model(f[:, idx], edges[:, idx][:, :, idx]), atol=1e-6
    )
    assert torch.isfinite(model(f, torch.zeros_like(edges))).all()


def test_paired_resamples_incidents_not_seeds():
    result = contrast([[1, 0, 1, 1]] * 3, [[0, 0, 1, 1]] * 3, ["a", "a", "b", "b"])
    assert result["incidents"] == 4 and result["micro"] == 0.25
    assert result["per_system"] == {"a": 0.5, "b": 0}


def test_missing_arm_or_tampered_receipt_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="arm"):
        score("temporal", {}, {})
    p = tmp_path / "evidence"
    p.write_bytes(b"bad")
    with pytest.raises(ValueError, match="digest"):
        check(p, "0" * 64)
