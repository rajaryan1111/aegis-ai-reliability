"""Closed local read protocol against scoped PostgreSQL and immutable Parquet."""

import hashlib
import json
from uuid import uuid4, uuid5

import psycopg
import pytest
from test_retrieval import seed_incident

from aegis.lab import ROOT
from aegis.store import FoundationStore, ScopeDenied


def wire(**params):
    return json.dumps(params).encode()


def test_only_registered_parameters_are_accepted():
    from aegis.read_tools import PassageSearch, parse_read

    for raw in (
        b'{"tool":"shell"}',
        b'{"tool":"find_passages","limit":1,"limit":2,"query":"pool"}',
        wire(tool="find_passages", limit=True, query="pool"),
        wire(tool="find_passages", limit=11, query="pool"),
        wire(tool="find_passages", limit=1, query="pool", tenant="foreign"),
        *(
            wire(tool="find_passages", query=q, limit=1)
            for q in (
                "https://host",
                "file.txt",
                "../work",
                "SELECT * FROM logs",
                "q" * 513,
            )
        ),
        wire(
            tool="read_window",
            service_ref=str(uuid4()),
            start="2026-12-01",
            end="2026-12-01",
            channel="latency",
        ),
        wire(
            tool="read_window",
            service_ref=str(uuid4()),
            start="2026-12-01T00:00:00Z",
            end="2026-12-01T01:00:00Z",
            channel="latency",
        ),
    ):
        with pytest.raises(ValueError, match="invalid_tool_request"):
            parse_read(raw)
    request = parse_read(wire(tool="find_passages", limit=10, query="连接池 DBQ-417"))
    assert isinstance(request, PassageSearch) and request.limit == 10


def test_window_checks_scope_freeze_and_registered_partition(db_roles, tmp_path):
    from aegis.read_tools import resolve

    key = seed_incident(db_roles, "a", tmp_path)
    worker = FoundationStore(db_roles["a_worker"])
    params = {
        "tool": "read_window",
        "service_ref": str(uuid5(key, "svc-01")),
        "start": "2026-12-01T00:00:00Z",
        "end": "2026-12-01T00:00:15Z",
        "channel": "latency",
    }
    result = resolve(worker, key, wire(**params), tmp_path)
    assert b"svc-01" not in result
    report = json.loads(result)
    assert report["items"] == [
        {"event_time": "2026-12-01T00:00:00+00:00", "value": 31.0}
    ]
    assert not report["truncated"]
    assert report["provenance"]["channel"] == "latency"
    assert resolve(worker, key, wire(**params), tmp_path) == result
    # Arrival is one second after the event at the start.
    assert (
        json.loads(
            resolve(
                worker,
                key,
                wire(**(params | {"end": "2026-12-01T00:00:00.500000Z"})),
                tmp_path,
            )
        )["items"]
        == []
    )
    with pytest.raises(ValueError, match="window_outside_cut"):
        resolve(
            worker, key, wire(**(params | {"end": "2026-12-01T00:01:31Z"})), tmp_path
        )
    with pytest.raises(ScopeDenied):
        resolve(FoundationStore(db_roles["b_worker"]), key, wire(**params), tmp_path)
    next(tmp_path.glob("*/*.parquet")).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="partition_integrity"):
        resolve(worker, key, wire(**params), tmp_path)


def test_cited_ids_filter_before_ranking_and_recheck_revocation(db_roles, tmp_path):
    from aegis.read_tools import resolve

    key = seed_incident(db_roles, "a", tmp_path)
    worker = FoundationStore(db_roles["a_worker"])
    corpus = json.loads((ROOT / "fixtures/runbooks/headings.json").read_bytes())
    safe = corpus["passages"][0]
    approved = uuid4()
    canary = uuid4()
    with psycopg.connect(db_roles["admin"]) as db:
        for ref, body in ((approved, safe), (canary, "DBQ-417 INTERNAL-CANARY")):
            db.execute(
                """INSERT INTO aegis.passage (tenant_id,resource_id,source_id,passage_id,document_id,
            revision,body,offset_start,acquired_at,valid_from,valid_until) VALUES
            (%s,%s,%s,%s,%s,2,%s,0,%s,%s,%s)""",
                (
                    *worker.registration(),
                    ref,
                    ref,
                    body,
                    corpus["acquired_at"],
                    corpus["valid_from"],
                    corpus["valid_until"],
                ),
            )

    def read(**params):
        return json.loads(resolve(worker, key, wire(**params), tmp_path))

    hits = read(tool="find_passages", query="DBQ-417", limit=1)
    assert [h["evidence_ref"] for h in hits["items"]] == [str(approved)]
    assert read(tool="read_evidence", evidence_ref=str(canary))["items"] == []
    quote = read(tool="read_evidence", evidence_ref=str(approved))["items"][0]
    assert (
        quote["body"] == safe
        and quote["content_sha256"] == hashlib.sha256(safe.encode()).hexdigest()
    )
    assert quote["offset_end"] - quote["offset_start"] == len(safe.encode())
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.passage SET revision=3 WHERE passage_id=%s", (approved,)
        )
    assert read(tool="read_evidence", evidence_ref=str(approved))["items"] == []
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            "UPDATE aegis.passage SET revision=2 WHERE passage_id=%s", (approved,)
        )
        db.execute(
            "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
            (approved,),
        )
    assert read(tool="read_evidence", evidence_ref=str(approved))["items"] == []


def test_serialized_result_cap_accounts_for_multibyte_and_metadata():
    from aegis.read_tools import encode_result

    incident = uuid4()
    items = [{"body": "界" * 2500}] * 3
    raw = encode_result(
        incident, "2026-12-01T00:00:00+00:00", {"tool": "read_evidence"}, items
    )
    result = json.loads(raw)
    assert len(raw) <= 16384 and result["truncated"] and result["items"] == items[:2]


def test_operator_registration_is_scoped_atomic_and_preserves_revocation(
    db_roles, tmp_path, monkeypatch, capsys
):
    from concurrent.futures import ThreadPoolExecutor

    from aegis.lab import register_runbooks

    a = seed_incident(db_roles, "a", tmp_path)
    b = seed_incident(db_roles, "b", tmp_path)

    # Each invocation owns one transaction, like the local CLI.
    def register(_):
        with psycopg.connect(db_roles["admin"]) as db:
            return register_runbooks(db, "a")

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(register, range(2))) == [False, True]
    import sys

    from aegis import lab

    monkeypatch.setattr(lab, "connections", lambda root: db_roles)
    monkeypatch.setattr(sys, "argv", ["aegis.lab", "runbooks", "--tenant", "a"])
    lab.main()
    assert capsys.readouterr().out == "already_registered\n"
    reader = FoundationStore(db_roles["a_worker"])
    rows = reader.passages(a)
    assert len(rows) == 6 and not FoundationStore(db_roles["b_worker"]).passages(b)
    with psycopg.connect(db_roles["admin"]) as db:
        assert db.execute(
            "SELECT count(*) FROM aegis.corpus_registration"
        ).fetchone() == (1,)
        db.execute(
            "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
            (rows[0]["passage_id"],),
        )
    with pytest.raises(ValueError, match="corpus_conflict"):
        register(None)
    assert len(reader.passages(a)) == 5
    with (
        psycopg.connect(db_roles["a_ingestor"]) as db,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        register_runbooks(db, "a")

    with psycopg.connect(db_roles["admin"]) as db:
        assert register_runbooks(db, "b")
    other = FoundationStore(db_roles["b_worker"])
    assert len(other.passages(b)) == 6 and not other.passages(b, rows[0]["passage_id"])


def test_registration_rolls_back_on_legacy_revoked_copy(db_roles):
    from aegis.lab import register_runbooks
    from aegis.read_tools import reviewed_passages

    scope = FoundationStore(db_roles["a_reader"]).registration()
    with psycopg.connect(db_roles["admin"]) as db:
        db.execute(
            """INSERT INTO aegis.passage(tenant_id,resource_id,source_id,document_id,body,revision,
        offset_start,acquired_at,valid_from,valid_until,revoked_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,clock_timestamp())""",
            (*scope, uuid4(), *reviewed_passages()[-1]),
        )
        with pytest.raises(ValueError, match="corpus_conflict"):
            register_runbooks(db, "a")
        assert db.execute("SELECT count(*) FROM aegis.passage").fetchone() == (1,)
        assert db.execute(
            "SELECT count(*) FROM aegis.corpus_registration"
        ).fetchone() == (0,)


@pytest.mark.parametrize("tool", ["find_passages", "read_evidence"])
def test_withdrawn_passage_is_unavailable_at_release(
    db_roles, tmp_path, monkeypatch, tool
):
    from aegis import read_tools
    from aegis.lab import register_runbooks

    incident = seed_incident(db_roles, "a", tmp_path)
    worker = FoundationStore(db_roles["a_worker"])
    with psycopg.connect(db_roles["admin"]) as db:
        assert register_runbooks(db, "a")

    search = wire(tool="find_passages", query="DBQ-417", limit=1)
    hits = json.loads(read_tools.resolve(worker, incident, search, tmp_path))
    ref = hits["items"][0]["evidence_ref"]
    request = search if tool == "find_passages" else wire(tool=tool, evidence_ref=ref)
    encode = read_tools.encode_result

    def withdraw_after_encoding(*args, **kwargs):
        result = encode(*args, **kwargs)
        assert json.loads(result)["items"][0]["evidence_ref"] == ref
        with psycopg.connect(db_roles["admin"]) as db:
            db.execute(
                "UPDATE aegis.passage SET revoked_at=clock_timestamp() WHERE passage_id=%s",
                (ref,),
            )
        return result

    monkeypatch.setattr(read_tools, "encode_result", withdraw_after_encoding)
    with pytest.raises(ValueError, match="passages_changed"):
        read_tools.resolve(worker, incident, request, tmp_path)


def test_empty_study_queries_abstain_despite_real_bm25_hits(db_roles, tmp_path):
    import csv

    from aegis.lab import register_runbooks
    from aegis.read_tools import resolve

    incident = seed_incident(db_roles, "a", tmp_path)
    with psycopg.connect(db_roles["admin"]) as db:
        assert register_runbooks(db, "a")
    reader = FoundationStore(db_roles["a_worker"])
    with (ROOT / "research/experiments/p3/retrieval_grading.csv").open(
        newline=""
    ) as data:
        queries = {row["query_id"]: row["query"] for row in csv.DictReader(data)}
    for qid in ("Q07", "Q08"):
        request = wire(tool="find_passages", query=queries[qid], limit=5)
        result = json.loads(resolve(reader, incident, request, tmp_path))
        assert result["items"]
        assert result["provenance"]["answer"] == {
            "decision": "abstained",
            "reason": "retrieval_only",
        }
        assert all("body" not in item for item in result["items"])
