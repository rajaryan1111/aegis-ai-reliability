"""Read-only local operator view of a disposable synthetic incident loop."""

import argparse
import hashlib
import secrets
from getpass import getpass
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated
from uuid import UUID

import psycopg
import uvicorn
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.middleware.trustedhost import TrustedHostMiddleware

from aegis.investigation import local_socket_dsn
from aegis.lab import control, initialize
from research.experiments.p4.demo import run, scenario

STYLE = """
*{box-sizing:border-box}body{margin:0;overflow-wrap:anywhere;background:#f6f7f5;color:#172721;font:1rem/1.55 Inter,system-ui,sans-serif}
header{background:#193c34;color:white;padding:.8rem max(5vw,1rem);font-weight:650}main{max-width:78rem;margin:auto;padding:2rem max(4vw,1rem)}
h1{font-size:clamp(1.65rem,4vw,2.6rem);margin:.75rem 0}h2,summary{font-size:1.2rem;font-weight:650}
section,details{margin:1rem 0;padding:1.2rem;background:white;border:1px solid #bacac2;border-radius:.5rem}
a{color:#075d50}summary{cursor:pointer}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:.45rem;border-bottom:1px solid #cedbd3}
caption{text-align:left;font-weight:650;margin-bottom:.6rem}code{overflow-wrap:anywhere}td{overflow-wrap:anywhere}.scroll{overflow:auto}
:focus-visible{outline:3px solid #b35404;outline-offset:3px}.skip{position:absolute;left:-100vw}.skip:focus{left:1rem;background:white;padding:.4rem}
"""


def text(value):
    return escape(str(value), quote=True) if value is not None else "—"


def page(title, body):
    return HTMLResponse(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{text(title)} · AEGIS</title><style>{STYLE}</style>
<body><a class="skip" href="#main">Skip to content</a><header>AEGIS · Offline simulation</header><main id="main" tabindex="-1">{body}</main></body></html>""")


def table(caption, columns, rows):
    head = "".join(f'<th scope="col">{text(label)}</th>' for _, label in columns)
    cells = "".join(
        "<tr>" + "".join(f"<td>{text(row[key])}</td>" for key, _ in columns) + "</tr>"
        for row in rows
    )
    if not cells:
        cells = f'<tr><td colspan="{len(columns)}">No records</td></tr>'
    return f'<div class="scroll" role="region" aria-label="{text(caption)}" tabindex="0"><table><caption>{text(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{cells}</tbody></table></div>'


def detail(data):
    body = f'<nav><a href="/">All incidents</a></nav><h1>Incident evidence</h1><p>Incident <code>{text(data["incident"])}</code><br>Target <code>{text(data["target"])}</code><br>Generation {text(data["generation"])} · Simulation minute {text(data["minute"])} · Fault enabled: {text(data["fault"])}</p>'
    for action in data["actions"]:
        body += f"<section><h2>{text(action['operation'])} · {text(action['state'])}</h2><p>Requested value: {text(action['desired'])} · Recorded prior value: {text(action['prior'])} · Applied value: {text(action['applied'])}</p><p>Approver: {text(action['approver'])}<br>Proposal: <code>{text(action['id'])}</code><br>Parent proposal: <code>{text(action['parent'])}</code><br>Proposal digest: <code>{text(action['digest'])}</code></p></section>"
    body += (
        "<details open><summary>Observer evidence</summary>"
        + table(
            "Synthetic minute samples",
            [
                ("minute", "Minute"),
                ("generation", "Generation"),
                ("requests", "Requests"),
                ("errors", "Errors"),
                ("latency", "p95 (ms)"),
                ("guard", "Guard"),
                ("observer", "Observer"),
            ],
            data["samples"],
        )
        + "</details>"
    )
    body += (
        "<details><summary>Audit history</summary>"
        + table(
            "Recorded transitions",
            [
                ("position", "Position"),
                ("event", "Event"),
                ("actor", "Actor"),
                ("at", "Time"),
                ("proposal", "Proposal"),
                ("hash", "Entry hash"),
            ],
            data["audit"],
        )
        + "</details>"
    )
    return page("Incident evidence", body)


def create_app(dsn, password):
    dsn = local_socket_dsn(dsn)
    if not password or not password.isascii() or not password.isprintable():
        raise ValueError("use a nonempty printable ASCII viewer password")
    expected = hashlib.sha256(password.encode()).digest()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    basic = HTTPBasic(auto_error=False)

    def authenticated(auth: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
        return (
            auth is not None
            and auth.username == "viewer"
            and secrets.compare_digest(
                hashlib.sha256(auth.password.encode()).digest(), expected
            )
        )

    @app.middleware("http")
    async def headers(request: Request, call_next):
        if len(request.headers.getlist("authorization")) > 1:
            response = PlainTextResponse("Invalid authorization", 400)
        elif request.headers.get("sec-fetch-site") == "cross-site":
            response = PlainTextResponse("Cross-site request denied", 403)
        else:
            response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            }
        )
        return response

    def denied():
        return PlainTextResponse(
            "Viewer login required",
            401,
            headers={"WWW-Authenticate": 'Basic realm="AEGIS simulation"'},
        )

    @app.exception_handler(psycopg.Error)
    async def database_unavailable(request: Request, exc: psycopg.Error):
        return PlainTextResponse("Simulation database unavailable", 503)

    @app.get("/")
    def index(ok: Annotated[bool, Depends(authenticated)]):
        if not ok:
            return denied()
        with psycopg.connect(dsn) as db:
            rows = db.execute("select * from p4.visible_fixtures()").fetchall()
        items = "".join(
            f'<li><a href="/targets/{target}">Incident {incident}</a> · Generation {generation}</li>'
            for target, incident, generation in rows
        )
        return page(
            "Incidents",
            "<h1>Incidents</h1>"
            + (f"<ul>{items}</ul>" if rows else "<p>No incidents in scope.</p>"),
        )

    @app.get("/targets/{target}")
    def history(target: UUID, ok: Annotated[bool, Depends(authenticated)]):
        if not ok:
            return denied()
        try:
            with psycopg.connect(dsn) as db:
                row = db.execute("select p4.case_history(%s)", (target,)).fetchone()
                if not row or not row[0]:
                    return PlainTextResponse("Unavailable", 404)
                return detail(row[0])
        except psycopg.errors.InsufficientPrivilege:
            return PlainTextResponse("Unavailable", 404)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unresolved", action="store_true")
    args = parser.parse_args()
    password = getpass("Choose a password for this temporary viewer session: ")
    if not password or not password.isascii() or not password.isprintable():
        raise ValueError("use a nonempty printable ASCII viewer password")
    with TemporaryDirectory(prefix="p5-", dir="/tmp") as folder:
        root = Path(folder) / "lab"
        initialize(root)
        control(root, "start")
        try:
            with scenario(root) as sim:
                run(sim, args.unresolved)
                print(
                    "Open http://127.0.0.1:8765 using viewer and your session password."
                )
                uvicorn.run(
                    create_app(sim[1]["viewer"], password),
                    host="127.0.0.1",
                    port=8765,
                    access_log=False,
                    proxy_headers=False,
                )
        finally:
            control(root, "stop")


if __name__ == "__main__":
    main()
