from dataclasses import replace

import pytest

from aegis.live.diagnosis import investigate
from aegis.live.ledger import SERVICES, Ledger, Observation

MS = 1_000_000
T = 1_800_000_000_000_000_000


def example(extra=0, shared=0, broken=False, missing=False, marker=True, orphan=False):
    ledger = Ledger()
    change = T + 16 * 250 * MS
    if marker:
        ledger.deploy(change, change + 1)
    for i in range(32):
        after = i >= 16
        new = after and i % 4 in (1, 2)
        inv = 2 + shared * after
        checkout = inv + 2 + extra * new
        for index, duration in enumerate([checkout + 2, checkout, inv]):
            if missing and index == 2 and after:
                continue
            parent = ("d" if orphan and index == 2 else "abc"[index - 1]) * 16
            row = Observation(
                SERVICES[index],
                "v2" if new and index == 1 else "v1",
                T + (250 * i + index) * MS,
                duration * MS,
                broken and after,
                f"{i + 1:032x}",
                "abc"[index] * 16,
                parent if index else "",
            )
            ledger.add(row, row.event_ns + duration * MS + MS)
    return ledger.snapshot(change, T + 8_000 * MS)


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"extra": 80}, "release"),
        ({"shared": 60}, "dependency"),
        ({"broken": True}, "dependency"),
        ({"shared": 60, "extra": 80}, "abstain"),
        ({"extra": 80, "missing": True}, "abstain"),
        ({"extra": 80, "marker": False}, "abstain"),
        ({"extra": 80, "orphan": True}, "abstain"),
        ({}, "healthy"),
    ],
)
def test_matched_controls_and_citations(kwargs, expected):
    cut = example(**kwargs)
    packet = investigate(cut, 1, 1)
    assert packet == investigate(cut, 1, 1)
    assert packet["outcome"] == expected
    assert (packet["onset"] is None) == (expected == "healthy")
    refs = {e["ref"] for e in packet["evidence"]}
    assert refs.issuperset(packet["next_refs"]) and packet["next_refs"]
    for candidate in packet["candidates"]:
        assert candidate["against"] and candidate["support"]
        assert candidate["refs"] and refs.issuperset(candidate["refs"])
    assert "rollback" not in str(packet).lower()
    if expected == "healthy":
        assert not packet["candidates"]
    if expected == "abstain":
        assert packet["missing"]


def test_no_rows_stale_or_unbalanced_is_not_healthy():
    cut = example()
    for partial in (
        replace(cut, rows=()),
        replace(cut, rows=cut.rows[:-1]),
        replace(cut, cutoff=cut.cutoff + 10_000 * MS),
    ):
        assert investigate(partial, 2, 1)["outcome"] == "abstain"


def test_recut_cannot_leak_evidence_metadata():
    cut = example(extra=80)
    earlier = replace(cut, cutoff=cut.cutoff - 700 * MS)
    expected = replace(
        earlier, rows=tuple(e for e in cut.rows if e.arrived_ns <= earlier.cutoff)
    )
    assert investigate(earlier, 1, 1) == investigate(expected, 1, 1)
    empty = str(investigate(replace(cut, rows=(), deployment=None), 1, 1))
    assert (
        "v2 traffic is visible" not in empty
        and "Both checkout revisions call" not in empty
    )


def test_child_contrast_hidden_by_overall_median():
    cut = example()
    v2 = {e.observation.trace for e in cut.rows if e.observation.revision == "v2"}
    rows = []
    for entry in cut.rows:
        row = entry.observation
        extra = (40 * (row.trace in v2) + 10 * (row.service != "inventory")) * MS
        if row.event_ns < cut.boundary:
            extra = 0
        rows.append(
            replace(
                entry,
                arrived_ns=entry.arrived_ns + extra,
                observation=replace(row, duration_ns=row.duration_ns + extra),
            )
        )
    packet = investigate(replace(cut, rows=tuple(rows)), 1, 1)
    assert packet["outcome"] == "abstain"
    assert "inventory" in packet["candidates"][1]["against"].lower()
