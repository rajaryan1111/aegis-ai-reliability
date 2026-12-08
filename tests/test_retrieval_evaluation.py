"""T06 metric and native-path checks on invented queries and labels."""

import hashlib
import json
import math
import sys

import psycopg
import pytest
from test_grading_packet import packet
from test_retrieval import seed_incident


def test_macro_metrics_separate_empty_relevance_and_multiple_grades():
    from research.experiments.p3.evaluate_retrieval import metrics

    grades = {
        "p": {"a": 1, "b": 2, "c": 0},
        "miss": {"a": 1},
        "empty": {"a": 0},
        "noise": {"a": 0},
    }
    ranks = {"p": ["c", "a", "b"], "miss": [], "empty": [], "noise": ["a"]}
    result = metrics(grades, ranks)
    assert result["positive_queries"] == 2
    assert result["recall_at_1"] == 0 and result["recall_at_5"] == 0.5
    assert result["mrr"] == 0.25
    ideal = 3 + 1 / math.log2(3)
    assert result["ndcg_at_5"] == pytest.approx((1 / math.log2(3) + 3 / 2) / ideal / 2)
    assert result["empty_relevance"] == {"queries": 2, "abstained": 1, "rate": 0.5}
    assert metrics({"q": {"a": 0}}, {"q": []})["ndcg_at_5"] is None
    assert metrics({"q": {"a": 2}}, {"q": ["a"]})["empty_relevance"]["rate"] is None


def test_frozen_grades_to_scoped_evaluation(db_roles, tmp_path, monkeypatch, capsys):
    from aegis.lab import register_runbooks
    from aegis.read_tools import reviewed_passages
    from aegis.store import FoundationStore
    from research.experiments.p3 import freeze_grades as intake
    from research.experiments.p3.evaluate_retrieval import evaluate, main

    incident = seed_incident(db_roles, "a", tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        assert register_runbooks(db, "a")
    reader = FoundationStore(db_roles["a_reader"])
    rows = []
    rated = []
    for qid, query in [("t1", "DBQ-417"), ("t2", "Zzzsyntheticterm")]:
        for body, *_ in reviewed_passages():
            row = [qid, query, hashlib.sha256(body.encode()).hexdigest(), body]
            rows.append([*row, ""])
            rated.append([*row, "2" if qid == "t1" and "DBQ-417" in body else "0"])
    blank = tmp_path / "template.csv"
    blank.write_bytes(packet(rows))
    monkeypatch.setattr(intake, "TEMPLATE", blank)
    monkeypatch.setattr(
        intake, "TEMPLATE_SHA256", hashlib.sha256(blank.read_bytes()).hexdigest()
    )
    submitted = tmp_path / "submission.csv"
    submitted.write_bytes(packet(rated))
    receipt = intake.freeze(submitted, tmp_path)
    digest = receipt["grades_sha256"]
    report = evaluate(reader, incident, tmp_path, digest)
    assert report["grades_sha256"] == digest and report["metrics"]["mrr"] == 1
    assert (
        report["metrics"]["empty_relevance"]["rate"] == 1
        and len(report["queries"]) == 2
    )
    monkeypatch.setattr(sys, "argv", ["evaluate", str(incident), str(tmp_path), digest])
    monkeypatch.setenv("AEGIS_RUN_DSN", db_roles["a_reader"])
    main()
    assert json.loads(capsys.readouterr().out) == report
    frozen = tmp_path / (digest + ".csv")
    frozen.chmod(0o600)
    with pytest.raises(ValueError, match="invalid_frozen_packet"):
        evaluate(reader, incident, tmp_path, digest)
    frozen.write_bytes(frozen.read_bytes() + b"\n")
    frozen.chmod(0o400)
    with pytest.raises(ValueError, match="grade_integrity"):
        evaluate(reader, incident, tmp_path, digest)
    frozen.chmod(0o600)
    frozen.write_bytes(submitted.read_bytes())
    frozen.chmod(0o400)
    with pytest.raises(ValueError, match="reader_required"):
        evaluate(FoundationStore(db_roles["a_ingestor"]), incident, tmp_path, digest)
    with pytest.raises(ValueError, match="corpus_mismatch"):
        evaluate(FoundationStore(db_roles["b_reader"]), incident, tmp_path, digest)
    from research.experiments.p3 import evaluate_retrieval as evaluator

    original = evaluator.lexical

    def revoke_during_ranking(rows, query):
        with psycopg.connect(db_roles["admin"]) as db:
            db.execute(
                "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE revoked_at IS NULL AND body LIKE 'Cache misses%'"
            )
        return original(rows, query)

    monkeypatch.setattr(evaluator, "lexical", revoke_during_ranking)
    with pytest.raises(ValueError, match="corpus_changed"):
        evaluate(reader, incident, tmp_path, digest)
    with pytest.raises(ValueError, match="corpus_mismatch"):
        evaluate(reader, incident, tmp_path, digest)
