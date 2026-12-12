from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from aegis.live.ledger import Ledger, Observation, load_snapshot, save_snapshot

T = 1_800_000_000_000_000_000
FIRST = Observation("gateway", "v1", T, 100, False, "1" * 32, "a" * 16, "")


def test_first_arrival_and_cutoff_are_immutable(tmp_path: Path):
    book = Ledger()
    assert book.add(FIRST, T + 101)
    assert not book.add(FIRST, T + 110)
    with pytest.raises(ValueError, match="conflict"):
        book.add(replace(FIRST, error=True), T + 125)
    assert not book.snapshot(T, T + 100).rows
    book.deploy(T, T + 130)
    before = book.snapshot(T, T + 128)
    assert before.deployment is None
    book.add(replace(FIRST, trace="b" * 32), T + 200)
    assert before == book.snapshot(T, T + 128)
    after = book.snapshot(T, T + 201)
    assert len(after.rows) == 2 and after.deployment == (T, T + 130)
    owner, key = uuid4(), bytes(range(32))
    digest = save_snapshot(tmp_path, owner, key, before)
    assert save_snapshot(tmp_path, owner, key, before) == digest
    assert load_snapshot(tmp_path, owner, key, digest) == before
    with pytest.raises((ValueError, OSError)):
        load_snapshot(tmp_path, uuid4(), key, digest)
    with pytest.raises(ValueError):
        load_snapshot(tmp_path, owner, bytes(32), digest)
    leaf = tmp_path / str(owner) / f"{digest}.json"
    leaf.write_bytes(leaf.read_bytes() + b" ")
    with pytest.raises(ValueError):
        load_snapshot(tmp_path, owner, key, digest)
    with pytest.raises(ValueError):
        load_snapshot(tmp_path, owner, key, "../escape")


@pytest.mark.parametrize(
    "patch",
    [
        {"service": "secret-canary"},
        {"revision": "v2"},
        {"error": 1},
        {"trace": "0" * 32},
        {"span": "1"},
        {"parent": "a" * 16},
        {"event_ns": 1.0},
        {"duration_ns": -1},
        {"duration_ns": True},
    ],
)
def test_reject_untrusted_fields(patch):
    with pytest.raises(ValueError):
        Ledger().add(replace(FIRST, **patch), T + 500)


def test_skew_reordering_and_capacity():
    book = Ledger()
    with pytest.raises(ValueError):
        book.add(FIRST, T + 50)
    with pytest.raises(ValueError):
        book.deploy(T + 1, T)
    for i in range(192):
        book.add(replace(FIRST, event_ns=T - i, trace=f"{i + 1:032x}"), T + 200 + i)
    with pytest.raises(ValueError):
        book.add(replace(FIRST, trace="b" * 32), T + 500)
    assert len(book.snapshot(T - 200, T + 500).rows) == 192
