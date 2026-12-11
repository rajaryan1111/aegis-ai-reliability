"""One proposal on one isolated loopback listener. No executor credentials."""

import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Annotated
from urllib.parse import parse_qsl, urlsplit

import psycopg
import uvicorn
from fastapi import Depends, Request
from fastapi.responses import PlainTextResponse
from psycopg.conninfo import conninfo_to_dict

from aegis.investigation import local_socket_dsn
from research.experiments.p5.operator import page, protected_app, text


def create_review_app(dsn, proposal, password, origin, finished):
    dsn = local_socket_dsn(dsn)
    fields = conninfo_to_dict(dsn)
    if not re.fullmatch(
        r"sim_[0-9a-f]{32}", str(fields.get("dbname"))
    ) or not re.fullmatch(r"approver_[0-9a-f]{32}", str(fields.get("user"))):
        raise ValueError("disposable approver login required")
    endpoint = urlsplit(origin)
    if (
        endpoint.hostname != "127.0.0.1"
        or origin != f"{endpoint.scheme}://127.0.0.1:{endpoint.port}"
        or endpoint.scheme not in {"http", "https"}
    ):
        raise ValueError("exact loopback origin required")
    app, authenticated, denied = protected_app(password, "approver")
    expected = hashlib.sha256(password.encode()).digest()
    key = secrets.token_bytes(32)
    cookie = "__Host-review-" + str(proposal)

    def token(session, digest):
        return hmac.digest(
            key, f"{session}/{proposal}/{digest}".encode(), "sha256"
        ).hex()

    @app.exception_handler(psycopg.errors.NoDataFound)
    @app.exception_handler(psycopg.errors.InsufficientPrivilege)
    async def unavailable(request, exc):
        return PlainTextResponse("Unavailable", 404)

    @app.api_route("/", methods=["GET", "POST"])
    async def decide(request: Request, ok: Annotated[bool, Depends(authenticated)]):
        if not ok:
            return denied()
        if request.headers.getlist("host") != [endpoint.netloc] or request.url.query:
            return PlainTextResponse("Invalid destination", 400)
        form = {}
        if request.method == "POST":
            if request.headers.getlist("origin") != [origin]:
                return PlainTextResponse("Invalid origin", 403)
            if request.headers.getlist("content-type") != [
                "application/x-www-form-urlencoded"
            ]:
                return PlainTextResponse("Invalid form", 400)
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 2048:
                    return PlainTextResponse("Form too large", 413)
                body.extend(chunk)
            try:
                form = dict(
                    parse_qsl(
                        body.decode("ascii"),
                        strict_parsing=True,
                        max_num_fields=4,
                        errors="strict",
                    )
                )
            except ValueError:
                return PlainTextResponse("Invalid form", 400)
            if form.keys() != {"csrf", "digest", "password", "decision"} or form[
                "decision"
            ] not in {"approve", "decline"}:
                return PlainTextResponse("Invalid decision", 400)
            session = request.cookies.get(cookie)
            if (
                not session
                or not secrets.compare_digest(
                    form["csrf"].encode(), token(session, form["digest"]).encode()
                )
                or not secrets.compare_digest(
                    hashlib.sha256(form["password"].encode()).digest(), expected
                )
            ):
                return PlainTextResponse("Reauthentication required", 403)
        with psycopg.connect(dsn) as db:
            row = db.execute("SELECT * FROM p4.review(%s)", (proposal,)).fetchone()
            if not row:
                return PlainTextResponse("Unavailable", 404)
            envelope, digest, state = row
            canonical = json.dumps(envelope, sort_keys=True, separators=(",", ":"))
            if (
                state != "AWAITING_APPROVAL"
                or envelope.get("mode") != "simulation"
                or envelope.get("proposal") != str(proposal)
                or hashlib.sha256(canonical.encode()).hexdigest() != digest
                or time.time() >= envelope["expires_epoch"]
            ):
                return PlainTextResponse("Stale or unavailable proposal", 409)
            if not form:
                session = secrets.token_urlsafe()
                response = page(
                    "Review proposal",
                    f"""<h1>Review proposal</h1>
                <p>Only the disposable fixture flag can change. Approval queues one action.
                Recovery requires independent observations. Restoring the prior value requires separate consent.</p>
                <h2>Exact change</h2><p>{text(envelope["operation"])} · {text(envelope["current"])} → {text(envelope["desired"])}</p>
                <h2>Policy and evidence</h2><pre>{text(json.dumps(envelope, sort_keys=True, indent=2))}</pre>
                <p>Proposal SHA-256 <code>{text(digest)}</code></p>
                <form method="post" action="/" autocomplete="off">
                <input type="hidden" name="csrf" value="{token(session, digest)}">
                <input type="hidden" name="digest" value="{text(digest)}">
                <label>Confirm your approver password<br><input required type="password" name="password"></label>
                <p>Decide on the exact digest shown above.</p>
                <button name="decision" value="decline">Decline</button>
                <button name="decision" value="approve">Approve</button></form>""",
                )
                response.set_cookie(
                    cookie,
                    session,
                    max_age=300,
                    secure=True,
                    httponly=True,
                    samesite="strict",
                )
                return response
            if form["digest"] != digest:
                return PlainTextResponse("Stale proposal", 409)
            decision = db.execute(
                "SELECT p4.decide(%s,%s,%s)",
                (proposal, digest, form["decision"] == "approve"),
            ).fetchone()
            if not decision:
                raise ValueError("missing fixture decision")
        finished(decision[0])
        return page(
            "Decision recorded",
            f'<h1>Decision recorded</h1><p role="status">{text(decision[0])}</p>',
        )

    return app


def browser_reviewer(password):
    def review(dsn, proposal):
        result = None

        def finish(state):
            nonlocal result
            result = state
            server.should_exit = True

        origin = "http://127.0.0.1:8766"
        app = create_review_app(dsn, proposal, password, origin, finish)
        server = uvicorn.Server(
            uvicorn.Config(
                app, host="127.0.0.1", port=8766, access_log=False, proxy_headers=False
            )
        )
        print(f"Open {origin} as approver. Re-enter your approver password to decide.")
        server.run()
        return result

    return review
