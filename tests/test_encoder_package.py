"""The optional encoder reads only pinned files even from a larger host cache."""

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from research.experiments.p3 import encode_pilot


def test_encoder_checks_actual_stage_before_copying(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr(tempfile, "tempdir", None)
    required = 10 * 1024**3 + sum(
        item["bytes"] for item in encode_pilot.MODEL_FILES.values()
    )

    def short_by_one(path):
        assert Path(path).is_dir() and Path(path).parent == tmp_path
        return SimpleNamespace(free=required - 1)

    monkeypatch.setattr(encode_pilot, "disk_usage", short_by_one)
    with (
        pytest.raises(ValueError, match="encoder_staging_disk_reserve"),
        encode_pilot.verified_snapshot(tmp_path),
    ):
        pytest.fail("encoder staged a snapshot below the reserve")


def test_platform_locks_pin_all_versions_including_cpu_wheel():
    directory = Path(encode_pilot.__file__).with_name("encoder")
    for profile, torch in (("linux-x86_64", "2.14.1+cpu"), ("macos-arm64", "2.14.1")):
        pins = encode_pilot.locked_versions(directory / f"requirements-{profile}.txt")
        assert len(pins) == len(dict(pins)) == 45
        assert dict(pins)["torch"] == torch


def test_application_python_denied_before_reading_study_or_model(tmp_path):
    check = subprocess.run(
        [sys.executable, "-I", encode_pilot.__file__, str(tmp_path), "--study-batch"],
        input=b"",
        capture_output=True,
        check=False,
    )
    assert check.returncode != 0
    assert any(
        error in check.stderr
        for error in (
            b"encoder_packages_changed",
            b"unqualified_encoder",
            b"external_encoder_package",
        )
    )


def test_model_staging_is_private_and_rejects_changed_tokenizer(tmp_path, monkeypatch):
    snapshot = tmp_path / encode_pilot.REVISION
    snapshot.mkdir()
    approved = b"reviewed tokenizer"
    monkeypatch.setattr(
        encode_pilot,
        "MODEL_FILES",
        {
            "tokenizer.json": {
                "bytes": len(approved),
                "sha256": hashlib.sha256(approved).hexdigest(),
            }
        },
    )
    blob = tmp_path / "blob"
    blob.write_bytes(approved)
    (snapshot / "tokenizer.json").symlink_to(blob)
    (snapshot / "unregistered.json").write_text("UNREVIEWED")
    encode_pilot.verify_files(snapshot)
    with encode_pilot.verified_snapshot(snapshot) as stage:
        assert [p.name for p in stage.iterdir()] == ["tokenizer.json"]
        blob.write_bytes(b"X" * len(approved))
        assert (stage / "tokenizer.json").read_bytes() == approved
    assert not stage.exists()
    with (
        pytest.raises(ValueError, match="model_integrity"),
        encode_pilot.verified_snapshot(snapshot),
    ):
        pytest.fail("modified tokenizer accepted")
