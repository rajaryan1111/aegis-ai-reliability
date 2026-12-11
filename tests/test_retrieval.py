"""T06. Filter with the real session and incident clock before scoring."""

from uuid import UUID, uuid4

import psycopg
import pytest

from aegis.ingestion import ingest_registered
from aegis.lab import FIXTURE
from aegis.replay import replay
from aegis.store import FoundationStore


def seed_incident(roles, tenant, root):
    store = FoundationStore(roles[tenant + "_ingestor"])
    case = ingest_registered(
        (FIXTURE / "manifest.json").read_bytes(),
        (FIXTURE / "telemetry.json").read_bytes(),
        store_root=root,
        tenant_id=store.tenant_id(),
    )
    incident = replay(store, store.ingest(case)["case_id"], root)
    assert incident is not None
    return incident


def test_t06_only_authorized_as_of_passages_are_scored(db_roles, tmp_path):
    from aegis.retrieval import search

    incident = seed_incident(db_roles, "a", tmp_path)
    other = seed_incident(db_roles, "b", tmp_path)
    reader = FoundationStore(db_roles["a_reader"])
    foreign = FoundationStore(db_roles["b_ingestor"])
    tenant, resource, source = reader.registration()
    ids = [uuid4() for _ in range(7)]
    with psycopg.connect(db_roles["admin"]) as db:
        for key, scope, acquired, start, end, body in [
            (
                ids[0],
                (tenant, resource, source),
                90,
                20,
                91,
                "Read pool saturation and checkout latency.",
            ),
            (
                ids[1],
                (tenant, resource, source),
                91,
                20,
                120,
                "pool future acquisition",
            ),
            (ids[2], (tenant, resource, source), 1, 91, 120, "pool future revision"),
            (ids[3], (tenant, resource, source), 1, 1, 90, "pool expired"),
            (ids[4], (UUID(int=2), resource, source), 1, 1, 120, "pool foreign canary"),
            (ids[5], (tenant, uuid4(), source), 1, 1, 120, "pool wrong resource"),
            (ids[6], (tenant, resource, uuid4()), 1, 1, 120, "pool wrong source"),
        ]:
            db.execute(
                """INSERT INTO aegis.passage(tenant_id,resource_id,source_id,passage_id,
                document_id,revision,body,offset_start,acquired_at,valid_from,valid_until)
                SELECT %s,%s,%s,%s,%s,1,%s,0,t+%s*interval '1 second',
                t+%s*interval '1 second',t+%s*interval '1 second'
                FROM (SELECT timestamptz '2026-12-01 00:00:00Z' AS t) clock""",
                (*scope, key, uuid4(), body, acquired, start, end),
            )
    hits = search(reader, incident, "POOL saturation")
    assert [h["passage_id"] for h in hits] == [ids[0]]
    assert "canary" not in str(hits)
    assert reader.passages(incident, ids[0]) == hits
    assert reader.passages(incident, ids[4]) == []
    assert reader.passages(other) == foreign.passages(incident) == []
    assert [h["passage_id"] for h in search(foreign, other, "pool")] == [ids[4]]
    assert search(reader, incident, "unrelated") == []
    with (
        psycopg.connect(db_roles["a_reader"], autocommit=True) as db,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        db.execute("SELECT body FROM aegis.passage")
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
            (ids[0],),
        )
    assert reader.passages(incident, ids[0]) == search(reader, incident, "pool") == []


def test_t06_lexical_order_and_fusion():
    from aegis.retrieval import fuse, lexical

    a, b, c = UUID(int=1), UUID(int=2), UUID(int=3)
    rows = [
        {"passage_id": key, "body": body}
        for key, body in [
            (b, "pool pressure"),
            (a, "pool pressure"),
            (c, "checkout latency"),
        ]
    ]
    assert lexical(rows, "pool") == [a, b]
    assert lexical(rows, "checkout latency") == [c]
    assert fuse([a, b], [b, c]) == [b, a, c]
    assert fuse([a, a, b], [b]) == [b, a]
    for query in ("", " " * 12, "q" * 513):
        with pytest.raises(ValueError):
            lexical(rows, query)


def test_recheck_after_scoring_withdraws_revoked_passage(monkeypatch):
    from aegis.retrieval import search

    reader = FoundationStore("unused")
    rows = iter([[{"passage_id": uuid4(), "body": "pool"}], []])
    monkeypatch.setattr(reader, "passages", lambda _: next(rows))
    assert search(reader, uuid4(), "pool") == []


def test_search_rejects_changed_passage_under_ranked_id(monkeypatch):
    from aegis.retrieval import search

    reader = FoundationStore("unused")
    original = {"passage_id": uuid4(), "body": "pool", "revision": 1}
    replacement = {**original, "body": "unrelated", "revision": 2}
    stable = {"passage_id": uuid4(), "body": "pool pressure", "revision": 1}
    reads = iter([[original, stable], [replacement, stable]])
    monkeypatch.setattr(reader, "passages", lambda _: next(reads))
    assert search(reader, uuid4(), "pool") == [stable]


def test_dense_queries_require_a_normalized_finite_384_vector():
    from aegis.retrieval import vector_literal

    assert vector_literal([1.0] + [0.0] * 383).startswith("[1.0,")
    for values in (
        [],
        [0.0] * 384,
        [float("nan")] * 384,
        [1.0] * 384,
        [True] + [0.0] * 383,
    ):
        with pytest.raises(ValueError):
            vector_literal(values)
