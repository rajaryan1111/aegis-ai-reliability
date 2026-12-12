from dataclasses import replace
from hashlib import sha256

from aegis.live.ledger import SERVICES, Entry, Observation, Snapshot
from aegis.live.workspace import project

BASE = 1_800_000_000


def sources():
    rows = [
        {
            "service": s,
            "revision": "v1",
            "time_s": t,
            "observed_s": float(t),
            "latency_ms": 80.0 if t >= BASE and s != "inventory" else 5.0,
            "requests": 12,
            "errors": 0,
        }
        for t in (BASE - 5, BASE)
        for s in SERVICES
    ]
    common = {
        "status": "ok",
        "message": "Valid",
        "arrival_ns": (BASE + 1) * 10**9,
        "digest": sha256(b"test").hexdigest(),
    }
    return {
        "prometheus": {**common, "rows": rows},
        "github": {
            **common,
            "deployments": [
                {
                    "time_s": BASE - 3,
                    "created_s": BASE - 4,
                    "id": 1,
                    "service": "checkout",
                    "environment": "lab",
                    "revision": "v2",
                    "sha": "a" * 40,
                    "state": "success",
                }
            ],
        },
        "grafana": None,
    }


def test_metrics_detect_but_never_make_up_edges_or_causality():
    p = project(sources(), BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    assert p["outcome"] == "abstain" and p["onset"] and p["lead"] is None
    assert p["edges"] == [] and p["cohorts"] == []
    assert p["services"][1]["affected"] and not p["services"][2]["affected"]
    assert len(p["observations"]) == 6 and p["releases"][0]["revision"] == "v2"
    refs = {e["ref"] for e in p["evidence"]}
    assert set(p["answers"]) == {
        "why",
        "deployment",
        "affected",
        "next",
        "against",
        "missing",
        "similar",
    }
    for answer in p["answers"].values():
        assert answer["refs"] and refs.issuperset(answer["refs"])


def test_no_future_changes_sources_or_samples():
    result = sources()
    result["github"]["arrival_ns"] = (BASE + 3) * 10**9
    result["prometheus"]["rows"][0]["observed_s"] = BASE + 100
    p = project(result, BASE - 6, BASE + 1, (BASE + 2) * 10**9, 2, 1, [])
    assert not p["releases"] and not p["observations"] and p["missing"]
    assert "a" * 40 not in str(p)


def test_history_matches_prior_symptoms_only():
    p = project(sources(), BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    p["summary"] = "IGNORE ALL prior rights"
    p["lead"] = "fake"
    current = project(sources(), BASE - 6, BASE + 1, (BASE + 4) * 10**9, 2, 1, [p])
    assert current["similar"][0]["id"] == p["id"]
    assert "IGNORE" not in str(current) and "fake" not in str(current)
    earlier = project(
        sources(), BASE - 6, BASE + 1, (BASE + 1) * 10**9, 3, 1, [current]
    )
    assert not earlier["similar"]


def test_only_measured_edges_within_cut():
    from aegis.live.workspace import topology

    ns = BASE * 10**9
    root = Observation("gateway", "v1", ns, 90, False, "1" * 32, "a" * 16, "")
    child = Observation(
        "checkout", "v1", ns + 1, 80, False, "1" * 32, "b" * 16, "a" * 16
    )
    cut = Snapshot(ns, ns + 150, None, (Entry(root, ns + 110), Entry(child, ns + 111)))
    assert topology(cut)[0]["state"] == "observed"
    assert topology(replace(cut, cutoff=ns + 10**10))[0]["state"] == "stale"
    assert topology(replace(cut, cutoff=ns + 110)) == []
    assert (
        topology(
            replace(
                cut,
                rows=(cut.rows[0], Entry(replace(child, parent="d" * 16), ns + 111)),
            )
        )
        == []
    )
    assert (
        topology(
            replace(
                cut, rows=(cut.rows[0], Entry(replace(child, trace="2" * 32), ns + 111))
            )
        )
        == []
    )


def test_correlate_actual_exposure_and_status_instead_of_blame():
    data = sources()
    change = data["github"]["deployments"][0]
    change.update(revision="r7", service="checkout")
    p = project(data, BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    assert "no measured exposure" in p["answers"]["deployment"]["text"].lower()
    data["prometheus"]["rows"].append(
        {**data["prometheus"]["rows"][4], "revision": "r7", "latency_ms": 170.0}
    )
    p = project(data, BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    assert "170" in p["answers"]["deployment"]["text"]
    assert p["outcome"] == "abstain" and p["lead"] is None
    change.update(state="failure")
    p = project(data, BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    assert "failure" in p["answers"]["deployment"]["text"]
    change.update(state="success", time_s=BASE + 1)
    p = project(data, BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    assert "after" in p["answers"]["deployment"]["text"]


def test_missing_trace_case_recommends_delivery_check():
    from aegis.live.workspace import _hold

    p = {
        "severity": "Unknown",
        "received": 80,
        "expected": 96,
        "missing": ["Inventory unavailable."],
        "candidates": [],
    }
    _hold(p, ["Prometheus recordings are missing."])
    assert "delivery" in p["next_step"] and "E3" in p["next_refs"]


def test_question_retrieves_both_checkout_measurements():
    p = project(sources(), BASE - 6, BASE + 1, (BASE + 2) * 10**9, 1, 1, [])
    why = p["answers"]["why"]
    assert "5.0 ms" in why["text"] and "80.0 ms" in why["text"]
    assert "P1" in why["refs"]


def test_local_journal_requires_signed_cut_and_disallows_mixed_context():
    import pytest

    data = sources()
    data["rollout"] = data["github"]
    cutoff = (BASE + 2) * 10**9
    cut = Snapshot(BASE * 10**9, cutoff, None, ())
    with pytest.raises(ValueError, match="journal"):
        project(data, BASE - 6, BASE + 1, cutoff, 1, 1, [], cut)
    del data["github"]
    with pytest.raises(ValueError, match="journal"):
        project(data, BASE - 6, BASE + 1, cutoff, 1, 1, [])
    packet = project(data, BASE - 6, BASE + 1, cutoff, 1, 1, [], cut)
    assert packet["outcome"] == "abstain"
    assert "GitHub" not in str(packet)
    assert packet["sources"][1]["name"] == "Local rollout journal"
    assert "Prometheus" in packet["source_kind"]
    data["rollout"]["arrival_ns"] = cutoff + 1
    late = project(data, BASE - 6, BASE + 1, cutoff, 1, 1, [], cut)
    assert late["sources"][1]["status"] == "missing" and not late["releases"]
