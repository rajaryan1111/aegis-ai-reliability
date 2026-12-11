"""Local P1 service API. The operator registers immutable artifact handles offline."""

import hashlib
import hmac
import json
import math
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from psycopg.conninfo import conninfo_to_dict
from pydantic import Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from aegis.ingestion import (
    MAX_ARTIFACT_BYTES,
    MAX_MANIFEST_BYTES,
    ClosedModel,
    Digest,
    IngestionError,
    StableID,
    _unique_object,
    ingest_registered,
    parse_manifest,
)
from aegis.investigation import Investigation
from aegis.replay import describe
from aegis.store import CapacityExceeded, ImportConflict, ScopeDenied
from aegis.verification import Decision, verify_checkpoint


class Registration(ClosedModel):
    manifest: Path
    manifest_sha256: Digest
    telemetry: Path


class Principal(ClosedModel):
    tenant_id: UUID
    token_sha256: Digest
    dsn: str
    artifact_handles: tuple[StableID, ...]


class Config(ClosedModel):
    store_root: Path
    principals: tuple[Principal, ...]
    artifacts: dict[StableID, Registration]


class CaseRequest(ClosedModel):
    source_id: UUID
    external_case_id: StableID
    revision: Annotated[int, Field(ge=1, le=2**31 - 1)]
    artifact_handle: StableID
    expected_sha256: Digest


class RunRequest(ClosedModel):
    profile: Literal["offline-trigger-v1", "offline-evidence-v2"]
    expected_revision: Annotated[int, Field(ge=1, le=2**31 - 1)]


@dataclass(frozen=True)
class Session:
    config: Config
    actor: Principal
    store: Investigation
    scope: tuple[UUID, UUID, UUID]


def error(status: int, code: str) -> JSONResponse:
    return JSONResponse(
        {
            "error": {
                "code": code,
                "request_id": str(uuid4()),
                "retryable": status in (429, 503),
            }
        },
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


def read_file(path: Path, cap: int, *, private: bool = False) -> bytes:
    if not path.is_absolute():
        raise OSError("invalid_registry_path")
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        meta = os.fstat(f.fileno())
        if not stat.S_ISREG(meta.st_mode):
            raise OSError("invalid_file")
        if private and (meta.st_uid != os.getuid() or meta.st_mode & 0o077):
            raise OSError("insecure_registry")
        body = f.read(cap + 1)
        if len(body) > cap:
            raise OSError("file_too_large")
        return body


def load_config(path: Path) -> Config:
    raw = read_file(path, 65536, private=True)
    json.loads(raw.decode(), object_pairs_hook=_unique_object)
    config = Config.model_validate_json(raw)
    if not config.store_root.is_absolute() or config.store_root.is_symlink():
        raise ValueError("invalid root")
    if len({p.token_sha256 for p in config.principals}) != len(config.principals):
        raise ValueError("ambiguous principal")
    for principal in config.principals:
        fields = conninfo_to_dict(principal.dsn)
        host = fields.get("host")
        if (
            not isinstance(host, str)
            or not host.startswith("/")
            or "hostaddr" in fields
            or "service" in fields
            or "," in host
        ):
            raise ValueError("local socket required")
    return config


def authorize(request: Request) -> Session:
    if (
        not request.client
        or request.client.host not in {"127.0.0.1", "::1"}
        or len(request.headers.getlist("host")) != 1
        or request.url.hostname not in {"localhost", "127.0.0.1", "::1"}
        or "cookie" in request.headers
        or "origin" in request.headers
        or request.scope["query_string"]
    ):
        raise HTTPException(403)
    headers = request.headers.getlist("authorization")
    if len(headers) != 1 or not headers[0].startswith("Bearer "):
        raise HTTPException(401)
    token = headers[0][7:]
    if not 43 <= len(token) <= 256 or not token.isascii():
        raise HTTPException(401)
    digest = hashlib.sha256(token.encode()).hexdigest()
    try:
        config = load_config(request.app.state.registry)
    except (OSError, ValueError, RecursionError, psycopg.Error):
        raise HTTPException(503) from None
    for actor in config.principals:
        if hmac.compare_digest(actor.token_sha256, digest):
            store = Investigation(actor.dsn)
            scope = store.registration()
            if scope[0] != actor.tenant_id:
                raise HTTPException(403)
            return Session(config, actor, store, scope)
    raise HTTPException(401)


def release_session(request: Request, session: Session) -> Session:
    current = authorize(request)
    if (
        current.scope != session.scope
        or current.actor.dsn != session.actor.dsn
        or current.config.store_root != session.config.store_root
    ):
        raise HTTPException(404)
    return current


def release_store(request: Request, session: Session) -> Investigation:
    return release_session(request, session).store


def publish(session: Session, body: CaseRequest) -> dict:
    if not session.store.can_ingest():
        raise HTTPException(403)
    artifact = session.config.artifacts.get(body.artifact_handle)
    if artifact is None or body.artifact_handle not in session.actor.artifact_handles:
        raise HTTPException(404)
    raw = read_file(artifact.manifest, MAX_MANIFEST_BYTES)
    if hashlib.sha256(raw).hexdigest() != artifact.manifest_sha256:
        raise HTTPException(503)
    try:
        manifest = parse_manifest(raw)
        scope = (session.actor.tenant_id, manifest.resource_id, manifest.source_id)
        if session.scope != scope:
            raise HTTPException(404)
        if (
            body.source_id != manifest.source_id
            or body.revision != manifest.revision
            or body.external_case_id != manifest.external_case_id
            or body.expected_sha256 != manifest.source_sha256
        ):
            raise HTTPException(422)
        prepared = ingest_registered(
            raw,
            read_file(artifact.telemetry, MAX_ARTIFACT_BYTES),
            store_root=session.config.store_root,
            tenant_id=session.actor.tenant_id,
        )
    except IngestionError as exc:
        session.store.quarantine(
            artifact.manifest_sha256, exc.code, scope=session.scope
        )
        raise
    receipt = session.store.ingest(prepared)
    return {
        "case_id": receipt["case_id"],
        "job_id": receipt["job_id"],
        "state": receipt["state"],
        "status_url": f"/v1/jobs/{receipt['job_id']}",
    }


def finite(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError
    return number


async def read_body[T: ClosedModel](request: Request, model: type[T]) -> T:
    if (
        request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/json"
    ):
        raise HTTPException(415)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 32768:
            raise HTTPException(413)
        raw.extend(chunk)
    try:
        json.loads(
            raw.decode(),
            object_pairs_hook=_unique_object,
            parse_constant=finite,
            parse_float=finite,
        )
        return model.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422) from None
    except (ValueError, RecursionError):
        raise HTTPException(400) from None


def create_app() -> FastAPI:
    app = FastAPI(
        docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False
    )
    app.state.registry = Path(os.environ["AEGIS_API_CONFIG"])

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        codes = {
            400: "malformed",
            401: "unauthenticated",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            413: "too_large",
            415: "unsupported_type",
            422: "invalid_request",
            503: "unavailable",
        }
        return error(exc.status_code, codes.get(exc.status_code, "request_failed"))

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        return error(422, "invalid_request")

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        try:
            response = await call_next(request)
        except CapacityExceeded:
            response = error(429, "capacity_exhausted")
            response.headers["Retry-After"] = "60"
            return response
        except ImportConflict:
            return error(409, "revision_conflict")
        except ScopeDenied:
            return error(403, "forbidden")
        except IngestionError as exc:
            return error(422, exc.code)
        except (psycopg.Error, OSError):
            return error(503, "unavailable")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/v1/cases", status_code=202)
    async def submit(request: Request, session: Annotated[Session, Depends(authorize)]):
        if "idempotency-key" in request.headers:
            raise HTTPException(400)
        body = await read_body(request, CaseRequest)
        current = await run_in_threadpool(release_session, request, session)
        return await run_in_threadpool(publish, current, body)

    @app.get("/v1/cases/{case_id}")
    def get_case(case_id: UUID, session: Annotated[Session, Depends(authorize)]):
        case = session.store.get_case(case_id, scope=session.scope)
        if case is None:
            raise HTTPException(404)
        return case

    @app.get("/v1/jobs/{job_id}")
    def get_job(job_id: UUID, session: Annotated[Session, Depends(authorize)]):
        job = session.store.get_job(job_id, scope=session.scope)
        if job is None:
            raise HTTPException(404)
        return job

    @app.get("/v1/incidents/{incident_id}")
    def get_incident(
        incident_id: UUID,
        request: Request,
        session: Annotated[Session, Depends(authorize)],
    ):
        incident = session.store.get_incident(incident_id)
        if incident is None:
            raise HTTPException(404)
        try:
            view = describe(session.store, incident, session.config.store_root)
            current = release_store(request, session).get_incident(incident_id)
            if current is None or current["case_id"] != incident["case_id"]:
                raise HTTPException(404)
            view.update(state=current["state"], revision=current["revision"])
            response = JSONResponse(jsonable_encoder(view))
        except ValueError:
            raise HTTPException(503) from None
        etag = '"' + hashlib.sha256(response.body).hexdigest() + '"'
        tags = [
            item.strip().removeprefix("W/")
            for item in request.headers.get("if-none-match", "").split(",")
        ]
        final = release_store(request, session).get_incident(incident_id)
        if final is None or final["case_id"] != current["case_id"]:
            raise HTTPException(404)
        if final["revision"] != current["revision"]:
            raise HTTPException(503)
        if etag in tags or "*" in tags:
            return Response(status_code=304, headers={"ETag": etag})
        response.headers["ETag"] = etag
        return response

    @app.post("/v1/incidents/{incident_id}/runs", status_code=202)
    async def start_run(
        incident_id: UUID,
        request: Request,
        session: Annotated[Session, Depends(authorize)],
    ):
        keys = request.headers.getlist("idempotency-key")
        if (
            len(keys) != 1
            or not 1 <= len(keys[0]) <= 128
            or not all(33 <= ord(c) <= 126 for c in keys[0])
        ):
            raise HTTPException(400)
        body = await read_body(request, RunRequest)
        key_digest = hashlib.sha256(keys[0].encode("ascii")).hexdigest()

        def submit_current():
            return release_store(request, session).submit(
                incident_id, body.expected_revision, body.profile, key_digest
            )

        receipt = await run_in_threadpool(submit_current)
        if receipt is None:
            raise HTTPException(404)
        return receipt

    @app.get("/v1/runs/{run_id}")
    def get_run(
        run_id: UUID, request: Request, session: Annotated[Session, Depends(authorize)]
    ):
        row = session.store.status(run_id)
        if row is None:
            raise HTTPException(404)
        evidence = row.pop("evidence")
        decision = verify_checkpoint(
            session.store, run_id, evidence, session.config.store_root
        )
        report = session.store.report(run_id) if evidence is not None else None
        current = release_store(request, session).status(run_id)
        if current is None or current["incident_id"] != row["incident_id"]:
            raise HTTPException(404)
        if report is not None:
            # Publication closes the read budget, so this count is final.
            row["reads"] = current["reads"]
            if (
                report["observation"] == "abstained"
                and decision.decision == "supported"
            ):
                decision = Decision("abstained", "terminal_observation_abstained")
        return {
            **row,
            "verification": decision,
            "report": {k: v for k, v in report.items() if k != "observation"}
            if report
            else None,
            "observation": evidence if decision.decision == "supported" else None,
            "permitted_actions": [],
        }

    return app
