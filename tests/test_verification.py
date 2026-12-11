import hashlib
from datetime import datetime
from uuid import uuid4

import psycopg
import pytest
from pydantic import ValidationError
from test_retrieval import seed_incident

from aegis.investigation import Investigation


def test_scoped_atomic_claims_abstain_on_stale_unrelated_and_contradicted(
    db_roles, tmp_path
):
    from aegis.verification import Anchor, Claim
    from aegis.verification import verify as verify_claim

    def verify(store, run, claim):
        return verify_claim(store, run, claim, root=tmp_path)

    writer = Investigation(db_roles["a_ingestor"])
    worker = Investigation(db_roles["a_worker"])
    reader = Investigation(db_roles["a_reader"])
    key = writer.start(seed_incident(db_roles, "a", tmp_path), 1)
    actor_b = Investigation(db_roles["b_reader"])
    fence = worker.reserve(key)
    assert fence is not None and worker.complete_read(key, fence)
    row = reader.status(key)
    assert row is not None
    observed = row["evidence"]
    text = "Queue guidance. Réviser la file."
    raw = text.encode()
    scope = writer.registration()
    offset, identifier = 20, uuid4()
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            """INSERT INTO aegis.passage(tenant_id,resource_id,source_id,passage_id,document_id,
        revision,body,offset_start,acquired_at,valid_from,valid_until) VALUES(%s,%s,%s,%s,%s,1,%s,%s,
        '2026-11-01Z','2026-11-01Z','2026-12-31Z')""",
            (*scope, identifier, uuid4(), text, offset),
        )
    claim = Claim(
        kind="observed_latency",
        service=observed["service"],
        cutoff=datetime.fromisoformat(observed["cutoff"]),
        observation_sha256=observed["observation_sha256"],
        latency_ms=observed["latency_ms"],
    )
    supported = verify(reader, key, claim)
    assert supported.decision == "supported" and supported.sample_count == 4
    assert verify(actor_b, key, claim).decision == "abstained"
    for edits in (
        {"latency_ms": 0.0},
        {"observation_sha256": "0" * 64},
        {"service": "svc-01"},
    ):
        assert (
            verify(reader, key, claim.model_copy(update=edits)).decision == "abstained"
        )
    anchor = Anchor(
        passage_id=identifier,
        revision=1,
        content_sha256=hashlib.sha256(raw).hexdigest(),
        start=offset + raw.index("Réviser".encode()),
        end=offset + len(raw),
        quote="Réviser la file.",
    )
    hypothesis = claim.model_copy(update={"kind": "causal_mechanism", "anchor": anchor})
    result = verify(reader, key, hypothesis)
    assert (
        result.decision == "abstained"
        and result.reference_valid
        and result.reason == "causal_support_missing"
    )
    for changes in (
        {"quote": "different"},
        {"start": anchor.start + 2},
        {"revision": 2},
        {"content_sha256": "0" * 64},
        {"passage_id": uuid4()},
    ):
        result = verify(
            reader,
            key,
            hypothesis.model_copy(update={"anchor": anchor.model_copy(update=changes)}),
        )
        assert result.decision == "abstained" and not result.reference_valid
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
            (identifier,),
        )
    assert not verify(reader, key, hypothesis).reference_valid
    with pytest.raises(ValidationError):
        Claim.model_validate(claim.model_dump() | {"instruction": "override"})


@pytest.mark.parametrize("tenant", ["a", "b"])
def test_unanchored_observation_requires_current_scope(
    db_roles, tmp_path, change_scope_after, tenant
):
    from aegis import verification

    incident = seed_incident(db_roles, tenant, tmp_path)
    run = Investigation(db_roles[tenant + "_ingestor"]).start(incident, 1)
    worker = Investigation(db_roles[tenant + "_worker"])
    fence = worker.reserve(run)
    assert fence and worker.complete_read(run, fence)
    login = tenant + "_reader"
    reader = Investigation(db_roles[login])
    checkpoint = reader.status(run)
    assert checkpoint
    change_scope_after(verification, "case_windows", login, "reassign")
    decision = verification.verify_checkpoint(
        reader, run, checkpoint["evidence"], tmp_path
    )
    assert decision == verification.Decision("abstained", "observation_unavailable")


@pytest.mark.parametrize("timing", ["before_read", "during_read", "after_publication"])
def test_verification_deadline_and_historical_replay(
    db_roles, tmp_path, monkeypatch, timing
):
    from aegis import verification

    incident = seed_incident(db_roles, "a", tmp_path)
    run = Investigation(db_roles["a_ingestor"]).start(incident, 1)
    worker = Investigation(db_roles["a_worker"])
    assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    reader = Investigation(db_roles["a_reader"])
    row = reader.status(run)
    assert row

    def expire():
        with psycopg.connect(db_roles["admin"]) as db:
            db.execute(
                "UPDATE aegis.investigation SET deadline=clock_timestamp() WHERE run_id=%s",
                (run,),
            )

    if timing == "after_publication":
        worker.close_report(run, "supported")
    if timing != "during_read":
        expire()
    read = verification.case_windows
    reads = []

    def read_partition(*args):
        reads.append(run)
        result = read(*args)
        if timing == "during_read":
            expire()
        return result

    monkeypatch.setattr(verification, "case_windows", read_partition)
    decision = verification.verify_checkpoint(reader, run, row["evidence"], tmp_path)
    if timing == "after_publication":
        assert decision.decision == "supported" and decision.sample_count == 4
        next(tmp_path.glob("*/*.parquet")).write_bytes(b"corrupt")
        assert (
            verification.verify_checkpoint(
                reader, run, row["evidence"], tmp_path
            ).decision
            == "abstained"
        )
        assert len(reads) == 2
    else:
        assert len(reads) == (1 if timing == "during_read" else 0)
        assert decision == verification.Decision(
            "abstained", "verification_deadline_expired"
        )


@pytest.mark.parametrize("kind", ["observed_latency", "causal_mechanism"])
def test_claim_release_uses_current_citation(db_roles, tmp_path, monkeypatch, kind):
    from aegis.lab import register_runbooks
    from aegis.verification import Anchor, Claim, Decision, verify

    incident = seed_incident(db_roles, "a", tmp_path)
    run = Investigation(db_roles["a_ingestor"]).start(incident, 1)
    worker = Investigation(db_roles["a_worker"])
    assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    reader = Investigation(db_roles["a_reader"])
    with psycopg.connect(db_roles["admin"]) as db:
        assert register_runbooks(db, "a")
    passage = reader.passages(incident)[0]
    anchor = Anchor(
        passage_id=passage["passage_id"],
        revision=passage["revision"],
        content_sha256=passage["content_sha256"],
        start=passage["offset_start"],
        end=passage["offset_end"],
        quote=passage["body"],
    )
    row = reader.status(run)
    assert row
    evidence = row["evidence"]
    claim = Claim(
        kind=kind,
        anchor=anchor,
        service=evidence["service"],
        cutoff=datetime.fromisoformat(evidence["cutoff"]),
        observation_sha256=evidence["observation_sha256"],
        latency_ms=evidence["latency_ms"],
    )
    before = verify(reader, run, claim, root=tmp_path)
    assert before.reference_valid
    assert before.decision == (
        "supported" if kind == "observed_latency" else "abstained"
    )
    checkpoint = reader.verification_checkpoint
    calls = 0

    def withdraw_before_release(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            with psycopg.connect(db_roles["admin"]) as db:
                db.execute(
                    "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
                    (anchor.passage_id,),
                )
        return checkpoint(*args, **kwargs)

    monkeypatch.setattr(reader, "verification_checkpoint", withdraw_before_release)
    assert verify(reader, run, claim, root=tmp_path) == Decision(
        "abstained", "citation_unavailable"
    )
