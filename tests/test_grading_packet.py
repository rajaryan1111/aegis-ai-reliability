"""Exercise the intake contract with invented pairs, never with study labels."""

import csv
import hashlib
import io
import os
from collections import defaultdict

import pytest


def packet(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream).writerows(
        [["query_id", "query", "passage_sha256", "passage", "grade"], *rows]
    )
    return stream.getvalue().encode()


def test_blank_study_grades_are_rejected(tmp_path):
    from research.experiments.p3 import freeze_grades as grades

    blank = tmp_path / "blank.csv"
    blank.write_bytes(grades.TEMPLATE.read_bytes())
    with pytest.raises(ValueError, match="invalid_grade"):
        grades.freeze(blank, tmp_path)
    assert list(tmp_path.iterdir()) == [blank]


def test_blank_packet_covers_each_reviewed_passage_once_per_query():
    from aegis.read_tools import reviewed_passages
    from research.experiments.p3.freeze_grades import template_rows

    passages = {body for body, *_ in reviewed_passages()}
    queries = defaultdict(set)
    texts = defaultdict(set)
    rows = template_rows()
    for qid, query, digest, body, grade in rows:
        assert qid and query.strip() and grade == ""
        assert hashlib.sha256(body.encode()).hexdigest() == digest
        queries[qid].add(query)
        texts[qid].add(body)
    assert len(rows) == 48 and len(queries) == 8 and len(passages) == 6
    assert len({query for group in queries.values() for query in group}) == 8
    assert all(len(group) == 1 for group in queries.values())
    assert all(group == passages for group in texts.values())


def test_private_freeze_validates_exact_pairs_and_preserves_original_bytes(
    tmp_path, monkeypatch
):
    from research.experiments.p3 import freeze_grades as grades

    rows = [
        ["one", "synthetic", "x", "first\nline", ""],
        ["one", "synthetic", "y", "second", ""],
    ]
    blank = tmp_path / "template.csv"
    blank.write_bytes(packet(rows))
    monkeypatch.setattr(grades, "TEMPLATE", blank)
    monkeypatch.setattr(
        grades, "TEMPLATE_SHA256", hashlib.sha256(blank.read_bytes()).hexdigest()
    )
    submitted = tmp_path / "input.csv"
    vault = tmp_path / "vault"
    vault.mkdir(mode=0o700)
    a, b = rows
    rated = [[*b[:-1], "2"], [*a[:-1], "0"]]
    for invalid in (
        rated[:1],
        rated + [rated[0]],
        [rated[0], rated[0]],
        [rated[0], [*a[:-1], ""]],
        [rated[0], [*a[:-1], "1.0"]],
        [rated[0], [*a[:-2], "changed", "1"]],
        [rated[0], [*a[:-1], "3"]],
        [rated[0], rated[1][:-1]],
        [*rated, ["extra", "new", "z", "third", "1"]],
        [rated[0], rated[1] + ["extra"]],
    ):
        submitted.write_bytes(packet(invalid))
        with pytest.raises(ValueError):
            grades.freeze(submitted, vault)
        assert not list(vault.iterdir())
    data = packet(rated)
    submitted.write_bytes(data)
    vault.chmod(0o755)
    with pytest.raises(ValueError, match="private_directory_required"):
        grades.freeze(submitted, vault)
    vault.chmod(0o700)
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(2) as pool:
        first, second = [pool.submit(grades.freeze, submitted, vault) for _ in range(2)]
        result = first.result()
        assert second.result() == result
    digest = hashlib.sha256(data).hexdigest()
    assert result["grades_sha256"] == digest and result["pairs"] == 2
    frozen = vault / (digest + ".csv")
    assert frozen.read_bytes() == data and frozen.stat().st_mode & 0o777 == 0o400
    assert grades.freeze(submitted, vault) == result
    os.chmod(frozen, 0o600)
    frozen.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="freeze_conflict"):
        grades.freeze(submitted, vault)


@pytest.mark.parametrize("linked", [False, True], ids=["checkout", "linked-worktree"])
def test_private_intake_rejects_worktree_paths(tmp_path, monkeypatch, linked):
    from research.experiments.p3 import freeze_grades as grades

    checkout = tmp_path / "checkout"
    checkout.mkdir()
    marker = checkout / ".git"
    if linked:
        marker.write_text("gitdir: ../metadata/worktrees/example\n")
    else:
        marker.mkdir()
    inside = checkout / "private"
    inside.mkdir(mode=0o700)
    alias = tmp_path / "alias"
    alias.symlink_to(checkout, target_is_directory=True)
    vault = tmp_path / "outside"
    vault.mkdir(mode=0o700)
    row = ["invented", "example query", "example digest", "example passage"]
    monkeypatch.setattr(grades, "template_rows", lambda: [[*row, ""]])
    data = packet([[*row, "1"]])
    external = tmp_path / "completed.csv"
    external.write_bytes(data)

    with pytest.raises(ValueError, match="outside_worktree_required"):
        grades.freeze(external, alias / "private")
    assert not list(inside.iterdir())

    local = inside / "completed.csv"
    local.write_bytes(data)
    with pytest.raises(ValueError, match="outside_worktree_required"):
        grades.freeze(alias / "private" / local.name, vault)
    assert not list(vault.iterdir())

    digest = hashlib.sha256(data).hexdigest()
    frozen = inside / (digest + ".csv")
    frozen.write_bytes(data)
    frozen.chmod(0o400)
    with pytest.raises(ValueError, match="outside_worktree_required"):
        grades.frozen_rows(inside, digest, grades.template_rows())
