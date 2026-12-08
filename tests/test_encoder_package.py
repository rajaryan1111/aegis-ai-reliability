"""The optional encoder reads only pinned files even from a larger host cache."""

import hashlib

import pytest

from research.experiments.p3 import encode_pilot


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
