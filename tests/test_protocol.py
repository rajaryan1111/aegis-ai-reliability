import itertools

from aegis.study import design


def test_groups_do_not_cross_split_or_reuse_cases():
    plan = design()
    assert plan == design()
    assert len(plan) == 36
    assert len({(x.system, x.target, x.channel) for x in plan}) == 36
    for system in ("alpha", "beta"):
        records = [x for x in plan if x.system == system]
        assert [x.split for x in records] == ["train"] * 10 + ["validation"] * 4 + [
            "development"
        ] * 4
        assert all(
            (b.start - a.start).total_seconds() >= 1200
            for a, b in itertools.pairwise(records)
        )


def test_t04_rebuild_development_manifest_features_and_check_selection():
    import hashlib
    import json
    import struct
    from dataclasses import asdict
    from pathlib import Path

    from aegis.study import simulate

    root = Path(__file__).resolve().parents[1]
    report = json.loads(
        (root / "research/experiments/p2/development.json").read_bytes()
    )
    assert report["profile"] == "synthetic-development-only"
    plan = design()
    manifest = json.dumps([asdict(c) for c in plan], default=str, sort_keys=True)
    assert json.loads(manifest) == report["manifest"]
    assert hashlib.sha256(manifest.encode()).hexdigest() == report["manifest_sha256"]
    assert (
        hashlib.sha256(
            (root / "research/experiments/p2/development.uv.lock").read_bytes()
        ).hexdigest()
        == report["lock_sha256"]
    )
    assert 0 < report["peak_process_rss_bytes"] <= 2 * 1024**3
    assert set(report["systems"]) == {"alpha", "beta"}
    for system, data in report["systems"].items():
        digest = hashlib.sha256()
        for case in plan:
            if case.system == system:
                for window in simulate(case):
                    for values in window.values.values():
                        digest.update(struct.pack("<3d", *values))
        assert digest.hexdigest() == data["features_sha256"]
        assert data["candidate_count"] == 6
        assert len(data["runs"]) == 19
        for method, seeds, count in (
            ("robust", (None,), 1),
            ("autoencoder", (17, 29, 43), 2),
            ("isolation_forest", (17, 29, 43), 4),
        ):
            for seed in seeds:
                group = [
                    r
                    for r in data["runs"]
                    if (r["method"], r["seed"]) == (method, seed)
                ]
                assert len(group) == count
                assert all(r["validation"]["false_per_hour"] <= 1 for r in group)
                best = max(
                    group,
                    key=lambda r: (
                        r["validation"]["hits"],
                        -r["validation"]["false_alarms"],
                    ),
                )
                assert [r for r in group if r["selected"]] == [best]
                for run in group:
                    dev = run["development"]
                    assert dev["events"] == dev["hits"] + dev["misses"] == 4
                    assert dev["delays_seconds"].count(None) == dev["misses"]
                    assert 0 <= dev["average_precision"] <= 1


def test_t04_changed_observation_fails_before_scoring(monkeypatch):
    import pytest

    from aegis import study

    case = study.design()[0]
    original = study.observations(case)
    monkeypatch.setattr(study, "observations", lambda _: original)
    original[0]["value"] += 0.000001
    with pytest.raises(ValueError, match="synthetic observation drift"):
        study.simulate(case)


def test_t05_frozen_predictions_and_full_candidate_controls():
    import hashlib
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    archive = json.loads((root / "research/experiments/p2/sealed.json").read_bytes())
    predictions = archive["predictions"]
    assert (
        hashlib.sha256(json.dumps(predictions, sort_keys=True).encode()).hexdigest()
        == archive["predictions_sha256"]
    )
    assert len({case["observation_sha256"] for case in predictions}) == 12
    assert archive["candidate_count"] == 6
    assert set(archive["systems"]) == {"gamma", "delta"}
    for system, methods in archive["systems"].items():
        cases = [case for case in predictions if case["system"] == system]
        assert len(cases) == 6
        assert set(methods) == {
            "deviation",
            "renamed",
            "identity",
            "prior",
            "random",
            "lexical",
        }
        for method, result in methods.items():
            assert len(result["ranks"]) == len(cases)
            assert result["mrr"] == sum(1 / r for r in result["ranks"]) / len(cases)
        for i, case in enumerate(cases):
            targets = set()
            for method, order in case["orders"].items():
                assert sorted(order) == [f"svc-{j}" for j in range(6)]
                targets.add(order[methods[method]["ranks"][i] - 1])
            assert len(targets) == 1
            assert case["orders"]["deviation"][0] == case["orders"]["renamed"][0]
