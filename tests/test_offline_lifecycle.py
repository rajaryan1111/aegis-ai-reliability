import json

import pytest

from research.experiments.p5 import lifecycle as lc


def test_fixed_case_lineage_and_digest_tamper(tmp_path):
    reference, diagnosis, lineage = lc.fixture()
    assert lineage["split"] == "development"
    assert lineage["prompt_sha256"] is None
    assert lineage["manifest_sha256"] == (
        "7a2b8830ac954ae5c422080c6872cee28b049d3ef87a217ec7ff2e0c711511f4"
    )
    outputs = []
    for scales in lc.APPROVED:
        artifact = lc.register_file(tmp_path, scales, lineage)
        outputs.append(lc.replay(artifact, reference, diagnosis))
        artifact.write_text('{"scales": [1, 1, 1]}')
        with pytest.raises(ValueError, match="integrity"):
            lc.replay(artifact, reference, diagnosis)
    assert outputs[0] != outputs[1]
    with pytest.raises(ValueError, match="unapproved"):
        lc.register_file(tmp_path, (0, 1, 1), lineage)


def test_substitution_with_consistent_digest_is_denied(tmp_path):
    reference, diagnosis, lineage = lc.fixture()
    path = lc.register_file(tmp_path, next(iter(lc.APPROVED)), lineage)
    data = json.loads(path.read_bytes())
    data["split"] = "final"
    raw = lc.encode(data)
    forged = tmp_path / lc.digest(raw)
    forged.write_bytes(raw)
    with pytest.raises(ValueError, match="unapproved"):
        lc.replay(forged, reference, diagnosis)


def test_drift_requires_two_eligible_windows_and_stable_scope():
    ref = lc.Coverage("alpha", "latency", "ms", 100, 5)
    high = lc.Coverage("alpha", "latency", "ms", 100, 15)
    assert lc.drift(ref, high, high) == "review"
    assert lc.drift(ref, ref, high) == "stable"
    assert (
        lc.drift(ref, high, lc.Coverage("alpha", "latency", "ms", 99, 15))
        == "insufficient"
    )
    assert (
        lc.drift(ref, high, lc.Coverage("alpha", "latency", "ms", 1, 1))
        == "missing_channel"
    )
    for system, unit in (("beta", "ms"), ("alpha", "seconds")):
        with pytest.raises(ValueError, match="scope"):
            lc.drift(ref, high, lc.Coverage(system, "latency", unit, 100, 15))
    with pytest.raises(ValueError, match="counts"):
        lc.drift(ref, high, lc.Coverage("alpha", "latency", "ms", 100, 101))


@pytest.fixture
def mlflow(monkeypatch):
    monkeypatch.setenv("MLFLOW_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("MLFLOW_ALLOW_FILE_STORE", "true")
    return pytest.importorskip("mlflow")


def test_mlflow_alias_rollback_and_replay(mlflow):
    result = lc.rehearse()
    before, changed, restored = result["history"]
    assert [row["version"] for row in result["history"]] == [1, 2, 1]
    assert before["model_sha256"] == restored["model_sha256"] != changed["model_sha256"]
    assert (
        before["output_sha256"] == restored["output_sha256"] != changed["output_sha256"]
    )
    assert before["run_id"] == restored["run_id"] != changed["run_id"]
    assert changed["previous_sha256"] == before["model_sha256"]
    assert restored["previous_sha256"] == changed["model_sha256"]


def test_audit_failure_blocks_alias_change(mlflow, monkeypatch):
    def fail(*args):
        raise OSError("audit unavailable")

    def forbidden(*args, **kwargs):
        pytest.fail("alias changed without durable audit")

    monkeypatch.setattr(lc, "audit", fail)
    monkeypatch.setattr(mlflow.MlflowClient, "set_registered_model_alias", forbidden)
    with pytest.raises(OSError, match="audit unavailable"):
        lc.rehearse()


def test_alias_substitution_stops_load(mlflow, monkeypatch):
    original = mlflow.MlflowClient.set_registered_model_alias

    def tamper(client, name, alias, version):
        original(client, name, alias, 2)

    monkeypatch.setattr(mlflow.MlflowClient, "set_registered_model_alias", tamper)
    with pytest.raises(ValueError, match="registry"):
        lc.rehearse()


def test_verification_rejects_different_case_and_symlink(tmp_path):
    reference, diagnosis, lineage = lc.fixture()
    path = lc.register_file(tmp_path, next(iter(lc.APPROVED)), lineage)
    with pytest.raises(ValueError, match="case integrity"):
        lc.replay(path, diagnosis, reference)
    moved = path.rename(tmp_path / "moved")
    path.symlink_to(moved)
    with pytest.raises(OSError):
        lc.replay(path, reference, diagnosis)


def test_offline_settings_required_before_import(monkeypatch):
    monkeypatch.delenv("MLFLOW_DISABLE_TELEMETRY", raising=False)
    with pytest.raises(ValueError, match="offline"):
        lc.rehearse()
