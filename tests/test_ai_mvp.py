import json

import pytest

from research.experiments.p3 import ai_mvp, freeze_grades


def test_machine_ballots_are_bound_to_original_pairs_and_position(tmp_path):
    tmp_path.chmod(0o700)
    template = freeze_grades.template_rows()
    for n in range(1, 5):
        order = ai_mvp.permutation(n if n < 4 else 1, len(template))
        pairs = [{"query": template[i][1], "passage": template[i][3]} for i in order]
        votes = [
            {"i": i, "grade": 0, "reason": "test fixture", "uncertain": False}
            for i in range(len(order))
        ]
        (tmp_path / f"blind{n}.json").write_text(json.dumps(pairs))
        (tmp_path / f"votes{n}.json").write_text(json.dumps(votes))
    votes = json.loads((tmp_path / "votes1.json").read_bytes())
    pairs = json.loads((tmp_path / "blind1.json").read_bytes())
    receipt, _, _ = ai_mvp.freeze(tmp_path, {})
    assert receipt["unanimous"] == 48 and not receipt["independent_human_validation"]
    assert (
        len(freeze_grades.frozen_rows(tmp_path, receipt["grades_sha256"], template))
        == 48
    )
    for key, value in (("grade", True), ("grade", -1), ("i", 1), ("reason", "")):
        with pytest.raises(ValueError, match="invalid_vote"):
            ai_mvp.ordered_votes(
                template, 1, pairs, [votes[0] | {key: value}, *votes[1:]]
            )
    with pytest.raises(ValueError, match="incomplete_packet"):
        ai_mvp.ordered_votes(template, 1, pairs, votes[:-1])
    pairs[0]["passage"] += "!"
    with pytest.raises(ValueError, match="changed"):
        ai_mvp.ordered_votes(template, 1, pairs, votes)
