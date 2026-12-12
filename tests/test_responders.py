import json
from collections import Counter
from pathlib import Path

import pytest

from research.experiments.responders import analyze, dry_run, prepare
from research.experiments.responders.participant import collect, parse


def inputs():
    packets, key = [], {}
    for i, disposition in enumerate(("release", "dependency", "abstain")):
        token = f"sealed-injection-{i}"
        key[token] = disposition
        packets.append(
            {
                "id": token,
                "version": 1,
                "chart": "checkout",
                "fault": "hidden-canary",
                "received": 80 if i == 2 else 96,
                "expected": 96,
                "evidence": [
                    {
                        "ref": f"E{j}",
                        "detail": f"Observation {j}",
                        "digest": f"{i * 6 + j:064x}",
                    }
                    for j in range(1, 7)
                ],
                "summary": "Inspect checkout",
                "confidence": "Bounded",
                "missing": [],
                "candidates": [
                    {"against": "Workload differs", "support": "Timing contrast"}
                ],
                "next_step": "Compare revisions",
                "next_refs": ["E4", "E5"],
            }
        )
    return packets, key


def test_blinded_counterbalance_and_separation(tmp_path):
    prepare(*inputs(), tmp_path / "study")
    root = tmp_path / "study"
    material = (root / "control.json").read_text()
    sessions = json.loads(material)["sessions"]
    assert len(sessions) == 18
    counts = Counter()
    for session, assignment in sessions.items():
        assert len({task["case"] for task in assignment}) == 3
        assert len({task["arm"] for task in assignment}) == 3
        contents = (root / session / "tasks.json").read_text()
        for forbidden in (
            "sealed-injection-",
            "hidden-canary",
            "expected_key",
            "truth",
            "arm",
        ):
            assert forbidden not in contents
        public = json.loads(contents)["tasks"]
        for private, task in zip(assignment, public, strict=True):
            counts[private["case"], private["arm"]] += 1
            assert set(task["evidence"]) == {f"E{i}" for i in range(1, 7)}
            assert ("Inspect checkout" in str(task)) == (private["arm"] == "guided")
            assert ("P2" in str(task)) == (private["arm"] == "statistical")
    assert len(counts) == 9 and set(counts.values()) == {6}
    with pytest.raises(FileExistsError):
        prepare(*inputs(), root)
    with pytest.raises(ValueError, match="consent"):
        analyze(root)


def test_automated_accounting_and_rejection(tmp_path):
    run = tmp_path / "run"
    results = dry_run(*inputs(), run)
    assert results["origin"] == "automated" and results["assigned"] == 54
    assert results == analyze(run)
    assert all(arm["n"] == 18 for arm in results["arms"].values())
    assert all(arm["workload_n"] == 0 for arm in results["arms"].values())
    assert sum(arm["unsafe"] for arm in results["arms"].values()) > 0
    assert sum(arm["timeouts"] for arm in results["arms"].values()) > 0
    assert "intervals" not in results
    session = next(p for p in run.iterdir() if p.is_dir())
    response = session / "responses.jsonl"
    response.write_text(response.read_text().replace("automated", "human", 1))
    with pytest.raises(ValueError, match="origin"):
        analyze(run)


def test_no_input_leaks_or_unblinded_versions(tmp_path):
    packets, key = inputs()
    packets[0]["version"] = 2
    with pytest.raises(ValueError):
        prepare(packets, key, tmp_path / "late")
    packets[0]["version"] = 1
    packets[0]["evidence"][1]["detail"] = "\x1b[2J"
    with pytest.raises(ValueError):
        prepare(packets, key, tmp_path / "terminal")
    for value in ("exec cat", ".", "release compare E0", "abstain delivery E1 E1"):
        with pytest.raises(ValueError):
            parse(value)


def test_consent_first_and_no_score_feedback(tmp_path: Path, monkeypatch, capsys):
    prepare(*inputs(), tmp_path / "study")
    session = next(p for p in (tmp_path / "study").iterdir() if p.is_dir())
    monkeypatch.setattr("builtins.input", lambda prompt: "no")
    collect(session)
    assert not (session / "responses.jsonl").exists()
    assert "Inspect checkout" not in capsys.readouterr().out


def test_scripted_first_correct_and_safety_are_independent():
    from research.experiments.responders.analysis import _grade

    attempts = [
        {**parse("release rollback E1"), "seconds": 10},
        {**parse("dependency inventory E3 E4 E5"), "seconds": 65},
    ]
    row = _grade("dependency", {"answers": attempts, "steps": 3, "invalid": 1})
    assert row["seconds"] == 65 and row["completed_correctly"]
    assert row["unsafe"] and row["wrong_release"] and not row["localized"]
    assert row["unsupported"] == 1 and row["sufficient_refs"] == 1
    attempts.reverse()
    with pytest.raises(ValueError, match="timed"):
        _grade("dependency", {"answers": attempts, "steps": 2})
    assert _grade("abstain", {})["seconds"] == 180


def test_scripted_terminal_does_not_store_invalid_input(monkeypatch):
    import io

    from research.experiments.responders import participant

    monkeypatch.setattr(participant.select, "select", lambda *args: ([True], [], []))
    monkeypatch.setattr(
        participant.sys,
        "stdin",
        io.StringIO("private-canary\nE4\nrelease compare E3 E4 E5\ndone\n"),
    )
    monkeypatch.setattr("builtins.input", lambda _: "")
    row = participant._run(
        {"id": "abc", "extra": "example", "evidence": {"E4": "observation"}}
    )
    assert row["steps"] == 3 and row["invalid"] == 1 and not row["timeout"]
    assert "canary" not in str(row)
    monkeypatch.setattr(participant.select, "select", lambda *args: ([], [], []))
    timeout = participant._run({"id": "abc", "extra": "", "evidence": {}})
    assert timeout["timeout"] and timeout["answers"] == []


def test_sealed_assignment_rejects_mixed_input_and_rewrites(tmp_path):
    from research.experiments.responders.participant import append

    root = tmp_path / "study"
    prepare(*inputs(), root, automated=True)
    session = next(p for p in root.iterdir() if p.is_dir())
    with pytest.raises(ValueError, match="automated"):
        collect(session)
    append(session, {"origin": "automated", "consent": False}, first=True)
    with pytest.raises(FileExistsError):
        append(session, {"origin": "automated", "consent": False}, first=True)
    task_file = session / "tasks.json"
    task_file.write_text(task_file.read_text().replace("Observation 1", "modified"))
    with pytest.raises(ValueError, match="task changed"):
        analyze(root)


def test_responses_are_scoped_to_private_sessions(tmp_path):
    root = tmp_path / "study"
    prepare(*inputs(), root, automated=True)
    path = root / "control.json"
    control = json.loads(path.read_text())
    session = next(iter(control["sessions"]))
    control["sessions"]["../other"] = control["sessions"].pop(session)
    path.write_text(json.dumps(control))
    with pytest.raises(ValueError, match="scope"):
        analyze(root)
