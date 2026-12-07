from datetime import UTC, datetime

from aegis.detection import Window
from aegis.sealed import predict, summarize


def test_rank_controls_are_complete_and_remapping_is_reversible():
    window = Window(
        datetime.now(UTC), {f"svc-{i}": (1.0, 0.0, 0.0) for i in range(6)}, {}
    )
    shift = Window(window.cutoff, window.values | {"svc-3": (1.0, 0.5, 0.0)}, {})
    controls = {"prior": list(window.values), "identity": list(reversed(window.values))}
    orders, evidence = predict(window, shift, controls, 17)
    assert set(orders) == {
        "prior",
        "identity",
        "random",
        "lexical",
        "deviation",
        "renamed",
    }
    assert all(sorted(order) == list(window.values) for order in orders.values())
    assert orders["deviation"][0] == orders["renamed"][0] == "svc-3"
    assert evidence["channel"] == "error_rate" and evidence["score"] == 50
    assert summarize([1, 3, None])["mrr"] == (1 + 1 / 3) / 3
    assert summarize([None])["top5"] == 0
