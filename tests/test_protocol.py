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
