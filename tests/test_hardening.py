"""Invented controls only. No study observations are needed by CI."""

import pytest

from research.experiments.hardening.archive import archive, digest, restore
from research.experiments.hardening.ranking import features, predict, signals
from research.experiments.hardening.study import metrics


def test_manifest_roundtrip_and_reject_change(tmp_path):
    source = tmp_path / "private"
    source.mkdir()
    (source / "case").write_bytes(b"test")
    saved = tmp_path / "saved"
    pin = archive(source, saved)
    restore(saved, tmp_path / "restored", pin)
    assert digest(source / "case") == digest(tmp_path / "restored/case")
    with pytest.raises(ValueError, match="manifest"):
        restore(saved, tmp_path / "bad", "0" * 64)
    (saved / "files.tar.gz").write_bytes(b"broken")
    with pytest.raises(ValueError, match="archive"):
        restore(saved, tmp_path / "wrong", pin)


def test_cutoff_and_missing_support():
    v = {
        "edges": [],
        "values": [[[0, 0, 0] for _ in range(6)] for _ in range(12)],
        "lag": [[0] * 6 for _ in range(12)],
    }
    v["values"][1][0] = [None] * 3
    v["lag"][2][0] = 2
    v["values"][2][0][0] = 900
    before = features(v, 2)
    v["values"][3][0][0] = 200
    v["values"][2][0][0] = -700
    assert features(v, 2) == before and signals(v, 2)[0] == 0
    assert signals(v, 4)[0] == 0


def test_directional_credit_requires_prior_change():
    v = {
        "edges": [[0, 1]],
        "values": [
            [[5 if i == 0 or (i == 1 and t >= 4) else 0, 0, 0] for i in range(6)]
            for t in range(12)
        ],
        "lag": [[0] * 6 for _ in range(12)],
    }
    _, s = features(v)
    assert s["hybrid"][0] > s["hybrid"][1]
    v["edges"] = [[1, 0]]
    _, s = features(v)
    assert s["hybrid"] == s["temporal"]
    assert not predict("hybrid", s["hybrid"], [1.0] * 12, 0.5)["released"]


def test_abstentions_do_not_inflate_top_k_or_precision():
    accept = predict("reference", [5, 0, 0, 0, 0, 0], [], 0)
    reject = predict("reference", [5, 5, 0, 0, 0, 0], [], 0)
    scores = metrics([accept, reject, accept], [{"target": t} for t in (0, 1, None)])
    assert scores["top3"] == scores["mrr"] == scores["precision"] == 0.5
    assert scores["control_rate"] == 1


def test_graph_quarantine_is_version_and_advisory_specific():
    from scripts.check_graph_audit import quarantined

    report = (
        "Found 4 known vulnerabilities and no adverse project statuses in 19 packages\n"
        "orjson 3.13.0 has 4 known vulnerabilities:\n"
    ) + "".join(
        f"- PYSEC-2026-{n}: example\n  No fix versions available\n"
        for n in range(4403, 4407)
    )
    assert quarantined(report)
    for original, changed in (
        ("3.13.0", "3.13.1"),
        ("4403", "4407"),
        ("No fix", "Fix"),
        ("4 known", "5 known"),
        ("no adverse", "one adverse"),
    ):
        assert not quarantined(report.replace(original, changed, 1))
