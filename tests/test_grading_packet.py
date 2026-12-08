"""Exercise the intake contract with invented pairs, never with study labels."""

import csv
import hashlib
import io
import os

import pytest


def packet(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream).writerows(
        [["query_id", "query", "passage_sha256", "passage", "grade"], *rows]
    )
    return stream.getvalue().encode()


def test_blank_study_grades_are_rejected(tmp_path):
    from research.experiments.p3 import freeze_grades as grades

    with pytest.raises(ValueError, match="invalid_grade"):
        grades.freeze(grades.TEMPLATE, tmp_path)
    assert not list(tmp_path.iterdir())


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
        [rated[0], [*a[:-2], "changed", "1"]],
        [rated[0], [*a[:-1], "3"]],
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
