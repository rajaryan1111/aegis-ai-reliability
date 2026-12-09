"""HTTP acceptance tests using real restricted PostgreSQL identities."""

import hashlib
import json
import secrets
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/owned"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": "Bearer " + token}


@pytest.fixture
def environment(tmp_path, monkeypatch, db_roles):
    from aegis.api import create_app

    manifest_bytes = (FIXTURE / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    telemetry = json.loads((FIXTURE / "telemetry.json").read_bytes())
    telemetry["observations"][0]["value"] = 33.0
    alternate = json.dumps(telemetry).encode()
    alternate_manifest = manifest | {
        "source_sha256": digest(alternate),
        "source_bytes": len(alternate),
    }
    alternate_bytes = json.dumps(alternate_manifest).encode()
    alternate_source = tmp_path / "telemetry.json"
    alternate_registration = tmp_path / "manifest.json"
    alternate_source.write_bytes(alternate)
    alternate_registration.write_bytes(alternate_bytes)
    tokens = {
        name: secrets.token_urlsafe(32)
        for name in ("a_ingestor", "a_reader", "b_ingestor", "b_reader")
    }
    config = {
        "store_root": str(tmp_path / "partitions"),
        "artifacts": {
            "owned-v1": {
                "manifest": str(FIXTURE / "manifest.json"),
                "telemetry": str(FIXTURE / "telemetry.json"),
                "manifest_sha256": digest(manifest_bytes),
            },
            "owned-conflict": {
                "manifest": str(alternate_registration),
                "telemetry": str(alternate_source),
                "manifest_sha256": digest(alternate_bytes),
            },
        },
        "principals": [
            {
                "token_sha256": digest(token.encode()),
                "tenant_id": str(UUID(int=2 if name.startswith("b_") else 1)),
                "dsn": db_roles[name],
                "artifact_handles": ["owned-v1", "owned-conflict"]
                if name == "a_ingestor"
                else ["owned-v1"],
            }
            for name, token in tokens.items()
        ],
    }
    path = tmp_path / "api.json"
    path.write_text(json.dumps(config))
    path.chmod(0o600)
    monkeypatch.setenv("AEGIS_API_CONFIG", str(path))
    app = create_app()
    payload = {
        key: manifest[key] for key in ("source_id", "external_case_id", "revision")
    }
    payload.update(
        artifact_handle="owned-v1", expected_sha256=manifest["source_sha256"]
    )
    return app, tokens, payload, alternate_manifest["source_sha256"], config, path


def client_for(app, *, peer="127.0.0.1", host="127.0.0.1"):
    transport = httpx.ASGITransport(app=app, client=(peer, 44444))
    return httpx.AsyncClient(transport=transport, base_url="http://" + host)


def assert_error(response, status):
    assert response.status_code == status
    assert set(response.json()) == {"error"}
    error = response.json()["error"]
    assert set(error) == {"code", "request_id", "retryable"}
    assert UUID(error["request_id"]).version == 4
    assert error["retryable"] is (status in {429, 503})
    return error["code"]


async def test_receipts_conflict_and_scoped_reads(environment):
    app, tokens, payload, alternate_hash, _, _ = environment
    async with client_for(app) as client:

        async def submit(actor, body):
            return await client.post(
                "/v1/cases", headers=bearer(tokens[actor]), json=body
            )

        first = await submit("a_ingestor", payload)
        assert first.status_code == 202, first.text
        receipt = first.json()
        assert set(receipt) == {"case_id", "job_id", "state", "status_url"}
        assert receipt["state"] == "ready"
        assert receipt["status_url"] == "/v1/jobs/" + receipt["job_id"]
        replay = await submit("a_ingestor", payload)
        assert replay.status_code == 202 and replay.json() == receipt
        conflict = payload | {
            "artifact_handle": "owned-conflict",
            "expected_sha256": alternate_hash,
        }
        assert_error(await submit("a_ingestor", conflict), 409)
        assert_error(await submit("b_ingestor", conflict), 404)
        assert_error(await submit("a_reader", payload), 403)
        case_path = "/v1/cases/" + receipt["case_id"]
        for path in (case_path, receipt["status_url"]):
            read = await client.get(path, headers=bearer(tokens["a_reader"]))
            assert read.status_code == 200
            assert read.json()["case_id"] == receipt["case_id"]
            assert "partition_path" not in read.text
            assert "fixture://" not in read.text
            foreign = await client.get(path, headers=bearer(tokens["b_ingestor"]))
            missing = await client.get(
                path.rsplit("/", 1)[0] + "/" + str(uuid4()),
                headers=bearer(tokens["b_ingestor"]),
            )
            assert assert_error(foreign, 404) == assert_error(missing, 404)
        second = await submit("b_ingestor", payload)
        assert second.status_code == 202
        assert second.json()["case_id"] != receipt["case_id"]
        assert second.json()["job_id"] != receipt["job_id"]


async def test_registration_rechecked_on_replay(environment):
    app, tokens, payload, _, config, path = environment
    headers = bearer(tokens["a_ingestor"])
    async with client_for(app) as client:
        created = await client.post("/v1/cases", headers=headers, json=payload)
        assert created.status_code == 202
        principal = config["principals"][0]
        principal["artifact_handles"] = []
        path.write_text(json.dumps(config))
        assert_error(await client.post("/v1/cases", headers=headers, json=payload), 404)
        principal["tenant_id"] = str(UUID(int=2))
        path.write_text(json.dumps(config))
        assert_error(
            await client.get(created.json()["status_url"], headers=headers), 403
        )
        config["principals"] = []
        path.write_text(json.dumps(config))
        assert_error(
            await client.get(created.json()["status_url"], headers=headers), 401
        )


async def test_handle_revoked_while_reading_case_request(environment):
    app, tokens, payload, _, config, path = environment

    async def upload():
        raw = json.dumps(payload).encode()
        yield raw[:1]
        config["principals"][0]["artifact_handles"] = []
        path.write_text(json.dumps(config))
        yield raw[1:]

    headers = bearer(tokens["a_ingestor"]) | {"Content-Type": "application/json"}
    async with client_for(app) as client:
        response = await client.post("/v1/cases", headers=headers, content=upload())
    assert_error(response, 404)
    assert not Path(config["store_root"]).exists()


async def test_partition_storage_failure_is_retryable(environment, db_roles):
    import psycopg

    app, tokens, payload, _, config, _ = environment
    headers = bearer(tokens["a_ingestor"])
    root = Path(config["store_root"])
    root.touch()
    async with client_for(app) as client:
        assert_error(await client.post("/v1/cases", headers=headers, json=payload), 503)
        with psycopg.connect(db_roles["admin"]) as db:
            assert db.execute("SELECT count(*) FROM aegis.quarantine").fetchone() == (
                0,
            )
            assert db.execute(
                "SELECT count(*) FROM aegis.case_manifest"
            ).fetchone() == (0,)
        root.unlink()
        retry = await client.post("/v1/cases", headers=headers, json=payload)
        assert retry.status_code == 202


async def test_boundary_and_error_redaction(environment, caplog):
    app, tokens, payload, _, config, path = environment
    headers = bearer(tokens["a_ingestor"])
    canary = "PRIVATE_FIXTURE_CANARY_13"
    async with client_for(app) as client:
        assert_error(await client.post("/v1/cases", json=payload), 401)
        for change in (
            {"private_text": canary},
            {"revision": True},
            {"artifact_handle": "../hidden"},
            {"expected_sha256": "invalid"},
        ):
            response = await client.post(
                "/v1/cases", headers=headers, json=payload | change
            )
            assert_error(response, 422)
            assert canary not in response.text
        for bad_json in (
            b'{"revision":1,"revision":2}',
            b'{"revision":NaN}',
            b'{"revision":1e999}',
            b"\xff",
        ):
            response = await client.post(
                "/v1/cases",
                headers=headers | {"Content-Type": "application/json"},
                content=bad_json,
            )
            assert_error(response, 400)
        assert_error(
            await client.post(
                "/v1/cases",
                headers=headers | {"Content-Type": "application/json"},
                content=b" " * 32769,
            ),
            413,
        )
        assert_error(
            await client.post(
                "/v1/cases",
                headers=headers,
                json=payload | {"expected_sha256": "0" * 64},
            ),
            422,
        )
        assert_error(
            await client.post(
                "/v1/cases",
                headers=headers,
                json=payload | {"external_case_id": canary},
            ),
            422,
        )
        assert_error(
            await client.get(
                "/v1/cases/" + str(uuid4()),
                headers=headers | {"Origin": "https://example.test"},
            ),
            403,
        )
        assert_error(
            await client.post(
                "/v1/cases", headers=headers | {"Cookie": "demo=1"}, json=payload
            ),
            403,
        )
        assert_error(
            await client.delete("/v1/cases/" + str(uuid4()), headers=headers), 405
        )
        assert_error(await client.post("/v1/actions", headers=headers, json={}), 404)
        config["artifacts"]["owned-v1"]["manifest_sha256"] = "0" * 64
        path.write_text(json.dumps(config))
        unavailable = await client.post("/v1/cases", headers=headers, json=payload)
        assert_error(unavailable, 503)
        assert str(path.parent) not in unavailable.text
        assert canary not in caplog.text
        assert tokens["a_ingestor"] not in caplog.text
    for peer, host in (("192.0.2.4", "127.0.0.1"), ("127.0.0.1", "elsewhere.test")):
        async with client_for(app, peer=peer, host=host) as client:
            assert_error(
                await client.post("/v1/cases", headers=headers, json=payload), 403
            )


async def test_rejected_registered_telemetry_is_quarantined(
    environment, db_roles, caplog
):
    import psycopg

    app, tokens, payload, _, config, path = environment
    artifact = config["artifacts"]["owned-conflict"]
    telemetry = json.loads(Path(artifact["telemetry"]).read_bytes())
    canary = "SYNTHETIC_TELEMETRY_CANARY"
    telemetry["observations"][0]["annotation"] = canary
    raw = json.dumps(telemetry).encode()
    Path(artifact["telemetry"]).write_bytes(raw)
    manifest = json.loads(Path(artifact["manifest"]).read_bytes())
    manifest.update(source_sha256=digest(raw), source_bytes=len(raw))
    new_manifest = json.dumps(manifest).encode()
    Path(artifact["manifest"]).write_bytes(new_manifest)
    artifact["manifest_sha256"] = digest(new_manifest)
    path.write_text(json.dumps(config))
    payload.update(artifact_handle="owned-conflict", expected_sha256=digest(raw))
    async with client_for(app) as client:
        response = await client.post(
            "/v1/cases", json=payload, headers=bearer(tokens["a_ingestor"])
        )
        assert assert_error(response, 422) == "invalid_telemetry"
        assert canary not in response.text and canary not in caplog.text
    with psycopg.connect(db_roles["admin"]) as db:
        assert db.execute("SELECT count(*) FROM aegis.case_manifest").fetchone() == (0,)
        assert db.execute(
            "SELECT reason, manifest_sha256 FROM aegis.quarantine"
        ).fetchall() == [("invalid_telemetry", digest(new_manifest))]
    with psycopg.connect(db_roles["b_ingestor"]) as db:
        assert db.execute("SELECT reason FROM aegis.quarantine").fetchall() == []


async def test_t03_conditional_incident_read_is_scoped(environment, db_roles):
    from aegis.replay import replay
    from aegis.store import FoundationStore

    app, tokens, payload, _, config, _ = environment
    async with client_for(app) as client:
        response = await client.post(
            "/v1/cases", headers=bearer(tokens["a_ingestor"]), json=payload
        )
        key = UUID(response.json()["case_id"])
        identifier = replay(
            FoundationStore(db_roles["a_ingestor"]), key, Path(config["store_root"])
        )
        url = f"/v1/incidents/{identifier}"
        headers = bearer(tokens["a_reader"])
        response = await client.get(url, headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["cutoff"] == "2026-12-01T00:01:15+00:00"
        assert data["state"] == "open" and data["permitted_actions"] == []
        assert (
            len(data["candidates"]) == 2
            and data["candidates"][0]["service"] == "svc-02"
        )
        assert data["candidates"][0]["channel"] == "latency"
        assert "label" not in response.text and "partition_path" not in response.text
        headers["If-None-Match"] = response.headers["etag"]
        assert (await client.get(url, headers=headers)).status_code == 304
        assert (
            await client.get(url, headers=headers | bearer(tokens["b_ingestor"]))
        ).status_code == 404
        assert (await client.get(url)).status_code == 401
        assert data["evidence"]["diagnosis_cutoff"] == "2026-12-01T00:01:30+00:00"
        partition = next(Path(config["store_root"]).glob("*/*.parquet"))
        partition.write_bytes(b"corrupt")
        assert_error(await client.get(url, headers=headers), 503)


async def test_run_read_revalidates_bytes_before_claim(environment, db_roles):
    from aegis.investigation import Investigation
    from aegis.replay import replay

    app, tokens, payload, _, config, _ = environment
    root = Path(config["store_root"])
    writer, worker = (
        Investigation(db_roles["a_ingestor"]),
        Investigation(db_roles["a_worker"]),
    )
    async with client_for(app) as client:
        response = await client.post(
            "/v1/cases", headers=bearer(tokens["a_ingestor"]), json=payload
        )
        incident = replay(writer, UUID(response.json()["case_id"]), root)
        assert incident is not None
        key = writer.start(incident, 1)
        url = f"/v1/runs/{key}"
        headers = bearer(tokens["a_reader"])
        initial = await client.get(url, headers=headers)
        assert (
            initial.status_code == 200
            and initial.json()["verification"]["decision"] == "abstained"
        )
        fence = worker.reserve(key)
        assert fence and worker.complete_read(key, fence)
        ready = await client.get(url, headers=headers)
        assert ready.json()["verification"]["decision"] == "supported"
        assert ready.json()["observation"]["service"] == "svc-02"
        assert ready.json()["permitted_actions"] == []
        assert (
            await client.get(url, headers=bearer(tokens["b_ingestor"]))
        ).status_code == 404
        assert (await client.get(url)).status_code == 401
        next(root.glob("*/*.parquet")).write_bytes(b"changed")
        changed = await client.get(url, headers=headers)
        assert (
            changed.json()["verification"]["decision"] == "abstained"
            and changed.json()["observation"] is None
        )


async def test_idempotent_run_submission(environment, db_roles):
    import asyncio

    from aegis.investigation import Investigation
    from aegis.replay import replay

    app, tokens, payload, _, config, _ = environment
    async with client_for(app) as client:
        owner = bearer(tokens["a_ingestor"])
        case = (await client.post("/v1/cases", headers=owner, json=payload)).json()
        incident = replay(
            Investigation(db_roles["a_ingestor"]),
            UUID(case["case_id"]),
            Path(config["store_root"]),
        )
        url = f"/v1/incidents/{incident}/runs"
        key = {"Idempotency-Key": str(uuid4())}
        body = {"profile": "offline-trigger-v1", "expected_revision": 1}

        async def submit():
            return await client.post(url, headers=owner | key, json=body)

        replies = await asyncio.gather(submit(), submit(), submit())
        assert all(r.status_code == 202 for r in replies)
        receipt = replies[0].json()
        assert all(r.json() == receipt for r in replies)
        assert (
            receipt["budget"]["model_requests"] == 0
            and receipt["budget"]["read_attempts"] == 2
        )
        assert (
            await client.get(receipt["status_url"], headers=owner)
        ).status_code == 200
        assert (
            await client.post(
                url, headers=owner | key, json=body | {"expected_revision": 2}
            )
        ).status_code == 409
        assert (
            await client.post(url, headers=bearer(tokens["a_reader"]) | key, json=body)
        ).status_code == 403
        assert (
            await client.post(
                url, headers=bearer(tokens["b_ingestor"]) | key, json=body
            )
        ).status_code == 404
        assert (await client.post(url, headers=owner, json=body)).status_code == 400
        assert (
            await client.post(url, headers=owner | key, json=body | {"shell": "x"})
        ).status_code == 422
        assert (
            await client.post(url, headers=owner | key, json=body | {"profile": "live"})
        ).status_code == 422
        for _ in range(4):
            assert (
                await client.post(
                    url, headers=owner | {"Idempotency-Key": str(uuid4())}, json=body
                )
            ).status_code == 202
        limited = await client.post(
            url, headers=owner | {"Idempotency-Key": str(uuid4())}, json=body
        )
        assert assert_error(limited, 429) == "capacity_exhausted"
        assert int(limited.headers["Retry-After"]) > 0
        worker = Investigation(db_roles["a_worker"])
        run_id = UUID(receipt["run_id"])
        fence = worker.reserve(run_id)
        assert fence and worker.complete_read(run_id, fence)
        worker.close_report(run_id, "abstained")
        assert (await submit()).json() == receipt
        assert (
            await client.post(
                url, headers=owner | {"Idempotency-Key": str(uuid4())}, json=body
            )
        ).status_code == 409
        import psycopg

        with psycopg.connect(db_roles["admin"]) as db:
            stored = db.execute(
                "SELECT receipt FROM aegis.run_request WHERE key_sha256=%s",
                (digest(key["Idempotency-Key"].encode()),),
            ).fetchone()
            assert stored == (receipt,)
            db.execute(
                "DELETE FROM aegis.principal_scope WHERE login_name='a_ingestor'"
            )
        assert (await submit()).status_code == 403


@pytest.mark.parametrize("tenant", ["a", "b"])
@pytest.mark.parametrize("surface", ["detail", "conditional", "run"])
@pytest.mark.parametrize(("change", "status"), [("revoke", 403), ("reassign", 404)])
async def test_evidence_release_requires_current_scope(
    environment, db_roles, change_scope_after, tenant, surface, change, status
):
    from test_retrieval import seed_incident

    from aegis import api
    from aegis.investigation import Investigation

    app, tokens, _, _, config, _ = environment
    incident = seed_incident(db_roles, tenant, Path(config["store_root"]))
    login = tenant + "_reader"
    headers = bearer(tokens[login])
    url = f"/v1/incidents/{incident}"
    async with client_for(app) as client:
        if surface == "run":
            run = Investigation(db_roles[tenant + "_ingestor"]).start(incident, 1)
            worker = Investigation(db_roles[tenant + "_worker"])
            fence = worker.reserve(run)
            assert fence and worker.complete_read(run, fence)
            worker.close_report(run, "supported")
            url = f"/v1/runs/{run}"
            change_scope_after(Investigation, "report", login, change)
        else:
            if surface == "conditional":
                headers["If-None-Match"] = (
                    await client.get(url, headers=headers)
                ).headers["etag"]
            change_scope_after(api, "describe", login, change)
        response = await client.get(url, headers=headers)
        assert_error(response, status)
        assert response.headers["cache-control"] == "no-store"
        assert "etag" not in response.headers


@pytest.mark.parametrize(
    ("surface", "rebind", "status"), [("conditional", False, 401), ("run", True, 404)]
)
async def test_evidence_release_rereads_bearer_registry(
    environment, db_roles, monkeypatch, surface, rebind, status
):
    from test_retrieval import seed_incident

    from aegis import api
    from aegis.investigation import Investigation

    app, tokens, _, _, config, path = environment
    incident = seed_incident(db_roles, "a", Path(config["store_root"]))
    headers = bearer(tokens["a_reader"])
    url = f"/v1/incidents/{incident}"
    if surface == "conditional":
        module, name = api, "describe"
        headers["If-None-Match"] = "*"
    else:
        run = Investigation(db_roles["a_ingestor"]).start(incident, 1)
        url = f"/v1/runs/{run}"
        module, name = api, "verify_checkpoint"
    read = getattr(module, name)

    def update_registry(*args):
        result = read(*args)
        principal = next(
            p for p in config["principals"] if p["dsn"] == db_roles["a_reader"]
        )
        if rebind:
            principal.update(tenant_id=str(UUID(int=2)), dsn=db_roles["b_reader"])
        else:
            config["principals"].remove(principal)
        path.write_text(json.dumps(config))
        return result

    monkeypatch.setattr(module, name, update_registry)
    async with client_for(app) as client:
        response = await client.get(url, headers=headers)
        assert_error(response, status)
        assert "etag" not in response.headers


async def test_conditional_read_tracks_revision_during_evidence_resolution(
    environment, db_roles, monkeypatch
):
    from test_retrieval import seed_incident

    from aegis import api
    from aegis.investigation import Investigation

    app, tokens, _, _, config, _ = environment
    incident = seed_incident(db_roles, "a", Path(config["store_root"]))
    run = Investigation(db_roles["a_ingestor"]).start(incident, 1)
    worker = Investigation(db_roles["a_worker"])
    describe = api.describe

    def reserve_after_read(*args):
        view = describe(*args)
        assert worker.reserve(run) == 1
        return view

    url = f"/v1/incidents/{incident}"
    headers = bearer(tokens["a_reader"])
    async with client_for(app) as client:
        initial = await client.get(url, headers=headers)
        assert initial.json()["state"] == "open"
        with monkeypatch.context() as patch:
            patch.setattr(api, "describe", reserve_after_read)
            changed = await client.get(
                url, headers=headers | {"If-None-Match": initial.headers["etag"]}
            )
        assert changed.status_code == 200
        assert (changed.json()["state"], changed.json()["revision"]) == (
            "investigating",
            2,
        )
        assert changed.headers["etag"] != initial.headers["etag"]
        current = await client.get(url, headers=headers)
        assert (changed.content, changed.headers["etag"]) == (
            current.content,
            current.headers["etag"],
        )
        cached = await client.get(
            url, headers=headers | {"If-None-Match": changed.headers["etag"]}
        )
        assert cached.status_code == 304


@pytest.mark.parametrize("profile", ["offline-trigger-v1", "offline-evidence-v2"])
async def test_run_http_preserves_terminal_deadline_abstention(
    environment, db_roles, monkeypatch, profile
):
    import psycopg
    from test_retrieval import seed_incident

    from aegis import api
    from aegis.investigation import Investigation

    app, tokens, _, _, config, _ = environment
    incident = seed_incident(db_roles, "a", Path(config["store_root"]))
    writer = Investigation(db_roles["a_ingestor"])
    receipt = writer.submit(incident, 1, profile, "a" * 64)
    assert receipt
    run = UUID(receipt["run_id"])
    worker = Investigation(db_roles["a_worker"])
    fence = worker.reserve(run)
    assert fence and worker.complete_read(run, fence)
    headers = bearer(tokens["a_reader"])
    url = receipt["status_url"]
    verify = api.verify_checkpoint

    def publish_at_deadline(*args):
        decision = verify(*args)
        assert decision.decision == "supported"
        with psycopg.connect(db_roles["admin"]) as db:
            db.execute(
                "UPDATE aegis.investigation SET deadline=clock_timestamp() WHERE run_id=%s",
                (run,),
            )
        worker.close_report(run, "supported")
        report = worker.report(run)
        assert report and report["observation"] == "abstained"
        return decision

    async with client_for(app) as client:
        with monkeypatch.context() as patch:
            patch.setattr(api, "verify_checkpoint", publish_at_deadline)
            first = await client.get(url, headers=headers)
        replay = await client.get(url, headers=headers)
        for response in (first, replay):
            assert response.status_code == 200
            view = response.json()
            assert view["report"]["decision"] == "abstained"
            assert view["verification"]["decision"] == "abstained"
            assert view["verification"]["sample_count"] is None
            assert view["observation"] is None


@pytest.mark.parametrize("profile", ["offline-trigger-v1", "offline-evidence-v2"])
async def test_run_poll_is_consistent_with_concurrent_report(
    environment, db_roles, monkeypatch, profile
):
    from test_retrieval import seed_incident

    from aegis import api
    from aegis.investigation import Investigation

    app, tokens, _, _, config, _ = environment
    incident = seed_incident(db_roles, "a", Path(config["store_root"]))
    receipt = Investigation(db_roles["a_ingestor"]).submit(
        incident, 1, profile, "a" * 64
    )
    assert receipt
    run = UUID(receipt["run_id"])
    worker = Investigation(db_roles["a_worker"])
    observed = profile == "offline-evidence-v2"
    if observed:
        assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
    verify = api.verify_checkpoint

    def finish_during_poll(*args):
        decision = verify(*args)
        if observed:
            reservation = worker.registry_step(run, "read_window")
            result = worker.registry_step(
                run, "read_window", fence=UUID(reservation["fence"])
            )
            assert result["state"] == "unavailable"
        else:
            assert worker.reserve(run) == 1 and worker.complete_read(run, 1)
        worker.close_report(run, "supported")
        return decision

    async with client_for(app) as client:
        headers = bearer(tokens["a_reader"])
        with monkeypatch.context() as patch:
            patch.setattr(api, "verify_checkpoint", finish_during_poll)
            first = await client.get(receipt["status_url"], headers=headers)
        later = await client.get(receipt["status_url"], headers=headers)
    assert first.status_code == later.status_code == 200
    poll, terminal = first.json(), later.json()
    assert terminal["state"] == "observed" and terminal["report"]
    assert terminal["reads"] == (2 if observed else 1)
    assert (
        terminal["verification"]["decision"] == "supported" and terminal["observation"]
    )
    if observed:
        assert poll == terminal
    else:
        assert (poll["state"], poll["reads"], poll["report"], poll["observation"]) == (
            "ready",
            0,
            None,
            None,
        )
    assert "evidence" not in poll and "evidence" not in terminal


@pytest.mark.parametrize("retry", [False, True])
async def test_run_submission_rechecks_bearer_after_body(environment, db_roles, retry):
    import psycopg
    from test_retrieval import seed_incident

    app, tokens, _, _, config, registry = environment
    incident = seed_incident(db_roles, "a", Path(config["store_root"]))
    url = f"/v1/incidents/{incident}/runs"
    headers = bearer(tokens["a_ingestor"]) | {
        "Idempotency-Key": str(uuid4()),
        "Content-Type": "application/json",
    }
    body = {"profile": "offline-trigger-v1", "expected_revision": 1}

    async def revoke_while_streaming():
        config["principals"] = [
            p for p in config["principals"] if p["dsn"] != db_roles["a_ingestor"]
        ]
        registry.write_text(json.dumps(config))
        yield json.dumps(body).encode()

    async with client_for(app) as client:
        if retry:
            assert (
                await client.post(url, headers=headers, json=body)
            ).status_code == 202
        assert_error(
            await client.post(url, headers=headers, content=revoke_while_streaming()),
            401,
        )
    with psycopg.connect(db_roles["admin"]) as db:
        assert db.execute("SELECT count(*) FROM aegis.run_request").fetchone() == (
            int(retry),
        )


@pytest.mark.parametrize("conditional", [False, True])
@pytest.mark.parametrize(("change", "status"), [("token", 401), ("scope", 404)])
async def test_incident_release_rechecks_authority_after_render(
    environment, db_roles, monkeypatch, conditional, change, status
):
    import psycopg

    from aegis import api
    from aegis.replay import replay
    from aegis.store import FoundationStore

    app, tokens, payload, _, config, registry = environment
    async with client_for(app) as client:
        receipt = await client.post(
            "/v1/cases", headers=bearer(tokens["a_ingestor"]), json=payload
        )
        assert receipt.status_code == 202
        incident = replay(
            FoundationStore(db_roles["a_ingestor"]),
            UUID(receipt.json()["case_id"]),
            Path(config["store_root"]),
        )
        url = f"/v1/incidents/{incident}"
        headers = bearer(tokens["a_reader"])
        if conditional:
            headers["If-None-Match"] = (await client.get(url, headers=headers)).headers[
                "etag"
            ]
        render = api.JSONResponse.render

        def withdraw_after_render(response, content):
            body = render(response, content)
            if "candidates" in content:
                if change == "token":
                    config["principals"] = [
                        p
                        for p in config["principals"]
                        if p["dsn"] != db_roles["a_reader"]
                    ]
                    registry.write_text(json.dumps(config))
                else:
                    with psycopg.connect(db_roles["admin"]) as db:
                        db.execute(
                            "UPDATE aegis.principal_scope SET resource_id=%s WHERE login_name=%s",
                            (uuid4(), "a_reader"),
                        )
            return body

        monkeypatch.setattr(api.JSONResponse, "render", withdraw_after_render)
        response = await client.get(url, headers=headers)
        assert_error(response, status)
        assert response.headers["cache-control"] == "no-store"
        assert "etag" not in response.headers
