"""Explicit T06 pgvector profile. Run with the offline pilot embeddings."""

import hashlib
import json
import math
import os
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from test_retrieval import seed_incident

from aegis.lab import ROOT, enable_dense
from aegis.retrieval import lexical, search, vector_literal
from aegis.store import FoundationStore


@pytest.fixture
def hybrid_profile(db_roles, tmp_path):
    name = {"1": "pilot.json", "2": "headings.json"}[
        os.environ.get("AEGIS_PILOT_REVISION", "2")
    ]
    raw = (ROOT / "fixtures/runbooks" / name).read_bytes()
    pilot = json.loads(raw)
    encoded = json.loads(Path(os.environ["AEGIS_PILOT_VECTORS"]).read_bytes())
    assert encoded["fixture_sha256"] == hashlib.sha256(raw).hexdigest()
    vectors = encoded["vectors"]
    n = len(pilot["passages"])
    assert len(vectors) == n + len(pilot["queries"])
    keys = [UUID(int=10 + i) for i in range(n)]
    incident = seed_incident(db_roles, "a", tmp_path)
    reader = FoundationStore(db_roles["a_reader"])
    scope = reader.registration()
    with psycopg.connect(db_roles["admin"]) as db:
        enable_dense(db)
        # Give inaccessible passages a perfect match to the semantic query.
        for i, body in enumerate(
            pilot["passages"]
            + ["foreign canary", "expired canary", "late canary", "revoked canary"]
        ):
            tenant = UUID(int=2) if i == n else scope[0]
            key = UUID(int=10 + i)
            db.execute(
                """INSERT INTO aegis.passage(tenant_id,resource_id,source_id,passage_id,
                document_id,revision,body,offset_start,acquired_at,valid_from,valid_until,revoked_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,0,%s,%s,%s,%s)""",
                (
                    tenant,
                    scope[1],
                    scope[2],
                    key,
                    key,
                    pilot["revision"],
                    body,
                    pilot["valid_until"] if i == n + 2 else pilot["acquired_at"],
                    pilot["valid_from"],
                    "2026-12-01T00:00:00Z" if i == n + 1 else pilot["valid_until"],
                    pilot["valid_from"] if i == n + 3 else None,
                ),
            )
            db.execute(
                """INSERT INTO aegis.passage_vector
              VALUES (%s,%s,%s,%s,%s::aegis_vector.vector(384))""",
                (
                    tenant,
                    key,
                    hashlib.sha256(body.encode()).hexdigest(),
                    encoded["model_sha256"],
                    vector_literal(vectors[i] if i < n else vectors[-1]),
                ),
            )
    results = []
    for i, query in enumerate(pilot["queries"]):
        vector = vectors[n + i]
        reference = sorted(
            keys, key=lambda k: -math.sumprod(vector, vectors[keys.index(k)])
        )
        dense = reader.nearest_passages(incident, vector_literal(vector))
        assert dense == reference
        words = lexical(reader.passages(incident), query)
        hits = search(reader, incident, query, embedding=vector)
        fused = [row["passage_id"] for row in hits]
        assert all(key in keys for key in words + fused)
        print(
            json.dumps(
                {
                    "query_index": i,
                    "lexical": [keys.index(k) for k in words],
                    "dense": [keys.index(k) for k in dense],
                    "fusion": [keys.index(k) for k in fused],
                }
            )
        )
        results.append((fused[0], keys[pilot["expected_top"][i]]))
    with (
        psycopg.connect(db_roles["a_reader"]) as db,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        db.execute("SELECT * FROM aegis.passage_vector")
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
            (keys[1],),
        )
    assert keys[1] not in reader.nearest_passages(incident, vector_literal(vectors[-1]))

    return results


def test_hybrid_scope_and_exact_order(hybrid_profile):
    assert len(hybrid_profile) == 2


def test_hybrid_expected_top(hybrid_profile):
    for actual, expected in hybrid_profile:
        assert actual == expected


def test_pgvector_matches_evaluator_dense_and_fused_orders(
    db_roles, graded_incident, tmp_path, monkeypatch
):
    from aegis.read_tools import scoped_reviewed_passages
    from research.experiments.p3 import evaluate_retrieval as evaluator

    incident, reader, digest = graded_incident
    pool = scoped_reviewed_passages(reader, incident)
    keys = sorted(pool)
    x = [1.0] + [0.0] * 383
    y = [0.0, 1.0] + [0.0] * 382
    # Identical directions exercise the database and evaluator UUID tie-breaks.
    docs = [x if i % 2 else y for i in range(len(keys))]
    queries = {row[0]: row[1] for row in evaluator.intake.template_rows()}
    assert list(queries) == ["t1", "t2"]
    monkeypatch.setattr(evaluator, "study_vectors", lambda *_: [*docs, x, y])
    with psycopg.connect(db_roles["admin"]) as db:
        enable_dense(db)
        for key, vec in zip(keys, docs, strict=True):
            db.execute(
                """INSERT INTO aegis.passage_vector
                   VALUES (%s,%s,%s,%s,%s::aegis_vector.vector(384))""",
                (
                    reader.tenant_id(),
                    key,
                    pool[key]["content_sha256"],
                    evaluator.encode_pilot.MODEL_FILES["model.safetensors"]["sha256"],
                    vector_literal(vec),
                ),
            )
    report = evaluator.evaluate(
        reader, incident, tmp_path, digest, compare=(tmp_path, tmp_path)
    )
    for (qid, query), vector in zip(queries.items(), (x, y), strict=True):
        ids = reader.nearest_passages(incident, vector_literal(vector))
        assert [pool[key]["content_sha256"] for key in ids] == report["arms"]["dense"][
            "queries"
        ][qid]
        hits = search(reader, incident, query, embedding=vector)
        assert [row["content_sha256"] for row in hits] == report["arms"]["fusion"][
            "queries"
        ][qid]


def test_t18_revocation_removes_indexed_copy_and_backup(db_roles, tmp_path):
    from test_retention import START, seed_canary

    from aegis.retention import maintain_passages

    reader, incident, scope, key = seed_canary(db_roles, tmp_path)
    query = vector_literal([1.0] + [0.0] * 383)
    with psycopg.connect(db_roles["admin"]) as db:
        enable_dense(db)
        db.execute(
            """INSERT INTO aegis.passage_vector
            SELECT tenant_id,passage_id,encode(sha256(convert_to(body,'UTF8')),'hex'),
            '53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db',
            %s::aegis_vector.vector(384) FROM aegis.passage""",
            (query,),
        )
        snapshot = maintain_passages(db, scope, START, backup=True)
        assert snapshot is not None
    assert reader.nearest_passages(incident, query) == [key]
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute("UPDATE aegis.passage SET revoked_at=%s", (START,))
        maintain_passages(db, scope, START, restore=snapshot)
        assert not db.execute("SELECT FROM aegis.passage_vector").fetchall()
        assert not db.execute("SELECT FROM aegis.passage_backup").fetchall()
    assert reader.nearest_passages(incident, query) == []
    assert reader.passages(incident) == []
