"""T06 metric and native-path checks on invented queries and labels."""

import hashlib
import json
import math
import os
import sys
from pathlib import Path
from subprocess import CompletedProcess

import psycopg
import pytest


@pytest.mark.parametrize("fault", ["weights", "count", "dimension", "zero"])
def test_encoder_receipt_rejects_wrong_model_or_vectors(monkeypatch, fault):
    from research.experiments.p3 import evaluate_retrieval as evaluator

    vector = [1.0] + [0.0] * 383
    payload = {
        "model_sha256": evaluator.encode_pilot.MODEL_FILES["model.safetensors"][
            "sha256"
        ],
        "vectors": [vector],
    }
    if fault == "weights":
        payload["model_sha256"] = "0" * 64
    elif fault == "count":
        payload["vectors"] = []
    elif fault == "dimension":
        vector.pop()
    else:
        vector[0] = 0.0

    def reply(command, **kwargs):
        assert "AEGIS_RUN_DSN" not in kwargs["env"]
        assert kwargs["env"]["TMPDIR"] == evaluator.gettempdir()
        assert json.loads(kwargs["input"]) == ["invented"]
        return CompletedProcess(command, 0, json.dumps(payload).encode())

    monkeypatch.setattr(evaluator.subprocess, "run", reply)
    with pytest.raises(
        ValueError, match="encoder_mismatch|invalid_embedding|invalid_norm"
    ):
        evaluator.study_vectors(Path("python"), Path("snapshot"), ["invented"])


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


def test_frozen_grades_to_scoped_evaluation(
    db_roles, tmp_path, monkeypatch, capsys, graded_incident
):
    from aegis.store import FoundationStore
    from research.experiments.p3.evaluate_retrieval import evaluate, main

    incident, reader, digest = graded_incident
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
    frozen.write_bytes((tmp_path / "submission.csv").read_bytes())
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


def test_three_arms_share_scope_and_grade_gate(
    db_roles, graded_incident, tmp_path, monkeypatch
):
    from aegis.read_tools import scoped_reviewed_passages
    from aegis.store import FoundationStore
    from research.experiments.p3 import evaluate_retrieval as evaluator

    incident, reader, digest = graded_incident
    pool = scoped_reviewed_passages(reader, incident)
    keys = sorted(pool)
    calls = []

    def known_vectors(_python, _snapshot, texts):
        calls.append(texts)
        x = [1.0, 0.0] + [0.0] * 382
        y = [0.0, 1.0] + [0.0] * 382
        return [x] * (len(keys) - 1) + [y, x, y]

    monkeypatch.setattr(evaluator, "study_vectors", known_vectors)
    compare = (Path("unused-python"), Path("unused-snapshot"))
    with pytest.raises(FileNotFoundError):
        evaluator.evaluate(reader, incident, tmp_path, "0" * 64, compare=compare)
    with pytest.raises(ValueError, match="corpus_mismatch"):
        evaluator.evaluate(
            FoundationStore(db_roles["b_reader"]),
            incident,
            tmp_path,
            digest,
            compare=compare,
        )
    assert not calls
    report = evaluator.evaluate(reader, incident, tmp_path, digest, compare=compare)
    assert calls == [[pool[k]["body"] for k in keys] + ["DBQ-417", "Zzzsyntheticterm"]]
    arms = report["arms"]
    assert (
        arms["bm25"]["metrics"]
        == evaluator.evaluate(reader, incident, tmp_path, digest)["metrics"]
    )
    expected = [pool[k]["content_sha256"] for k in keys]
    assert report["passage_sha256_by_uuid_order"] == expected
    unsigned = {key: value for key, value in report.items() if key != "result_sha256"}
    encoded = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(encoded).hexdigest() == report["result_sha256"]
    semantic_first = [expected[-1], *expected[:-1]]
    assert arms["dense"]["queries"] == {"t1": expected, "t2": semantic_first}
    assert arms["fusion"]["queries"]["t2"] == semantic_first[:5]
    assert arms["fusion"]["queries"]["t1"][0] == arms["bm25"]["queries"]["t1"][0]
    assert arms["dense"]["metrics"]["empty_relevance"]["rate"] == 0

    def revoked(*args):
        with psycopg.connect(db_roles["admin"]) as db:
            db.execute(
                "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
                (keys[0],),
            )
        return known_vectors(*args)

    monkeypatch.setattr(evaluator, "study_vectors", revoked)
    with pytest.raises(ValueError, match="corpus_changed"):
        evaluator.evaluate(reader, incident, tmp_path, digest, compare=compare)


@pytest.mark.skipif(
    "AEGIS_TEST_ENCODER_PYTHON" not in os.environ, reason="optional pinned CPU encoder"
)
def test_three_arm_cli_with_offline_encoder(
    db_roles, graded_incident, tmp_path, monkeypatch, capsys
):
    from research.experiments.p3.evaluate_retrieval import main

    incident, _, digest = graded_incident
    monkeypatch.setenv("AEGIS_RUN_DSN", db_roles["a_reader"])
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "evaluate",
            str(incident),
            str(tmp_path),
            digest,
            "--compare",
            os.environ["AEGIS_TEST_ENCODER_PYTHON"],
            os.environ["AEGIS_TEST_SNAPSHOT"],
        ],
    )
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["profile"] == "scoped-exact-comparison-v1"
    assert [
        len(report["arms"][arm]["queries"]["t2"]) for arm in ("bm25", "dense", "fusion")
    ] == [0, 6, 5]


@pytest.mark.parametrize(
    "change", ["missing_registration", "passage_id", "document_id"]
)
def test_grading_requires_registered_passage_identities(
    db_roles, graded_incident, tmp_path, monkeypatch, change
):
    from aegis.lab import register_runbooks
    from research.experiments.p3 import evaluate_retrieval as evaluator

    incident, reader, digest = graded_incident
    with psycopg.connect(db_roles["admin"]) as db:
        if change == "missing_registration":
            assert register_runbooks(db, "b")
            db.execute(
                "DELETE FROM aegis.corpus_registration WHERE tenant_id=%s",
                (reader.tenant_id(),),
            )
        elif change == "passage_id":
            db.execute("UPDATE aegis.passage SET passage_id=gen_random_uuid()")
        else:
            db.execute("UPDATE aegis.passage SET document_id=gen_random_uuid()")
    assert len(reader.passages(incident)) == 6
    monkeypatch.setattr(
        evaluator, "lexical", lambda *args: pytest.fail("ranking started")
    )
    with pytest.raises(ValueError, match="corpus_mismatch"):
        evaluator.evaluate(reader, incident, tmp_path, digest)


def test_private_study_workflow(graded_incident, tmp_path, monkeypatch):
    from research.experiments.p3 import study_workflow as workflow

    incident, reader, digest = graded_incident
    # All rows and labels in graded_incident belong to its invented template.
    directory = tmp_path / "private"
    directory.mkdir(mode=0o700)
    submitted = tmp_path / "submission.csv"
    monkeypatch.setattr(
        workflow.subprocess,
        "check_output",
        lambda cmd, **kw: "a" * 40 if kw.get("text") else b"",
    )
    plan = workflow.inputs(reader, incident)
    args = (reader, incident, directory, submitted, tmp_path, tmp_path)
    with pytest.raises(FileNotFoundError):
        workflow.finish(*args)
    assert list(directory.iterdir()) == []
    workflow.freeze_grades.publish_private(
        directory, "study-inputs.json", workflow.encoded(plan)
    )
    vector = [1.0] + [0.0] * 383
    monkeypatch.setattr(
        workflow.evaluate_retrieval,
        "study_vectors",
        lambda _python, _snapshot, texts: [vector] * len(texts),
    )
    workflow.finish(*args)
    receipt = json.loads((directory / "intake-receipt.json").read_bytes())
    report = (directory / "comparison.json").read_bytes()
    assert receipt["grades_sha256"] == json.loads(report)["grades_sha256"] == digest
    assert (
        receipt["study_inputs_sha256"]
        == hashlib.sha256(workflow.encoded(plan)).hexdigest()
    )
    timing = json.loads(next(directory.glob("timing-*.json")).read_bytes())
    assert timing["result_sha256"] == json.loads(report)["result_sha256"]
    assert timing["batch_duration_ns"].keys() == {
        "bm25_batch",
        "encoding_batch",
        "cosine_batch",
        "fusion_batch",
    }
    assert all(ns >= 0 for ns in timing["batch_duration_ns"].values())
    assert set(json.loads(report)["arms"]) == {"bm25", "dense", "fusion"}
    workflow.finish(*args)
    assert (directory / "comparison.json").read_bytes() == report
    # Same invented labels, different submitted bytes must not replace the first receipt.
    changed = tmp_path / "reexported.csv"
    changed.write_bytes(b"\xef\xbb\xbf" + submitted.read_bytes())
    with pytest.raises(ValueError, match="freeze_conflict"):
        workflow.finish(reader, incident, directory, changed, tmp_path, tmp_path)
    assert len(list(directory.glob("timing-*.json"))) == 2
    monkeypatch.setattr(
        workflow, "inputs", lambda *_: {**plan, "analysis_commit": "changed"}
    )
    with pytest.raises(ValueError, match="study_inputs_changed"):
        workflow.finish(*args)


def test_operator_preparation_is_repeatable_without_grades(
    db_roles, tmp_path, monkeypatch
):
    from research.experiments.p3 import study_workflow
    from research.experiments.p3.prepare_local_study import prepare

    directory = tmp_path / "evaluation"
    directory.mkdir(mode=0o700)
    partitions = tmp_path / "partitions"
    partitions.mkdir()
    # A development checkout may contain edits while running this integration test.
    monkeypatch.setattr(
        study_workflow.subprocess,
        "check_output",
        lambda cmd, **kw: "a" * 40 if kw.get("text") else b"",
    )
    incident = prepare(db_roles, partitions, directory)
    manifest = directory / "study-inputs.json"
    original = manifest.read_bytes()
    assert str(incident) == json.loads(original)["incident_id"]
    assert len(json.loads(original)["registered_passage_ids"]) == 6
    assert prepare(db_roles, partitions, directory) == incident
    assert list(directory.iterdir()) == [manifest]
    assert manifest.read_bytes() == original
