"""Scoped local operator screens for a disposable synthetic incident loop."""

import argparse
import base64
import hashlib
import secrets
from datetime import UTC, datetime
from getpass import getpass
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Annotated
from uuid import UUID

import psycopg
import uvicorn
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.middleware.trustedhost import TrustedHostMiddleware

from aegis.investigation import local_socket_dsn
from aegis.lab import control, initialize
from research.experiments.p4.demo import run, scenario
from research.experiments.p4.simulation import review

STYLE = """
*{box-sizing:border-box}body{margin:0;overflow-wrap:anywhere;background:#f6f7f5;color:#172721;font:1rem/1.55 Inter,system-ui,sans-serif}
header{background:#193c34;color:white;padding:.8rem max(5vw,1rem);font-weight:650}main{max-width:78rem;margin:auto;padding:2rem max(4vw,1rem)}
h1{font-size:clamp(1.65rem,4vw,2.6rem);margin:.75rem 0}h2,summary{font-size:1.2rem;font-weight:650}
section,details{margin:1rem 0;padding:1.2rem;background:white;border:1px solid #bacac2;border-radius:.5rem}
button,input{font:inherit;padding:.5rem;margin:.45rem 0;max-width:100%}button{background:#193c34;color:#fff;border:0;cursor:pointer;padding:.65rem 1rem}button+button{background:#fff;color:#193c34;border:1px solid}pre{white-space:pre-wrap;overflow-wrap:anywhere}tr:target{background:#fff0c4}
a{color:#075d50}summary{cursor:pointer}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:.45rem;border-bottom:1px solid #cedbd3}
caption{text-align:left;font-weight:650;margin-bottom:.6rem}code{overflow-wrap:anywhere}td{overflow-wrap:anywhere}.scroll{overflow:auto}
:focus-visible{outline:3px solid #b35404;outline-offset:3px}.skip{position:absolute;left:-100vw}.skip:focus{left:1rem;background:white;padding:.4rem}
"""


def text(value):
    return escape(str(value), quote=True) if value is not None else "—"


def page(title, body, *, mode="Offline simulation"):
    return HTMLResponse(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{text(title)} · AEGIS</title><style>{STYLE}</style>
<body><a class="skip" href="#main">Skip to content</a><header>AEGIS · {text(mode)}</header><main id="main" tabindex="-1">{body}</main></body></html>""")


def table(caption, columns, rows, *, timeline=False):
    head = "".join(f'<th scope="col">{text(label)}</th>' for _, label in columns)
    cells = "".join(
        (
            f'<tr tabindex="-1" id="minute-{text(row["generation"])}-{text(row["minute"])}">'
            if timeline
            else "<tr>"
        )
        + "".join(f"<td>{text(row[key])}</td>" for key, _ in columns)
        + "</tr>"
        for row in rows
    )
    if not cells:
        cells = f'<tr><td colspan="{len(columns)}">No records</td></tr>'
    table_id = "observations" if timeline else "transitions"
    return f'<div id="{table_id}-filter"></div><div class="scroll" role="region" aria-label="{text(caption)}" tabindex="0"><table id="{table_id}"><caption>{text(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{cells}</tbody></table></div>'


def investigation(data):
    samples = data["samples"]
    current = next(
        (
            row
            for row in samples
            if row["generation"] == data["generation"]
            and row["minute"] == data["minute"]
        ),
        None,
    )
    if not samples:
        status = "No observations. Collect a baseline before proposing a change."
    elif not current:
        status = "Stale observations. Collect a sample for the current generation and minute."
    elif current["requests"] < 30:
        status = "Insufficient traffic. Collect at least 30 requests in a minute."
    else:
        status = "Current minute observed."
    trigger = data["trigger"]
    basis = "No qualifying degradation window recorded."
    if trigger:
        minute, generation = int(trigger["minute"]), int(trigger["generation"])
        basis = f"""At <a href="#minute-{generation}-{minute}">minute {minute}, generation {generation}</a>,
        {text(trigger["errors"])} of {text(trigger["requests"])} requests failed. The p95 latency was
        {text(trigger["latency"])} ms. The highest p95 in the preceding five minutes was
        {text(trigger["baseline"])} ms. <a href="#minute-{generation}-{minute - 5}">Inspect the baseline</a>.
        <br>Evidence digest <code>{text(trigger["evidence"])}</code>"""
    recommendation = "Collect more evidence before requesting a change."
    if data["actions"]:
        action = data["actions"][-1]
        recommendation = {
            "AWAITING_APPROVAL": "Review the exact proposal and its evidence before deciding.",
            "QUEUED": "Wait for the fixture runner. Do not submit a second proposal.",
            "UNCERTAIN": "Reconcile the receipt before retrying or considering rollback.",
            "VERIFYING": "Await three consecutive healthy minutes from the independent observer.",
            "RESOLVED": "Review the independent verdict and retain the audit history.",
            "MANUAL": "Escalate for manual review. A restore needs a separate proposal and consent.",
        }.get(action["state"], recommendation)
        if action["stale"]:
            recommendation = "Stale proposal. Recheck scope and request a fresh review."
    elif (
        current
        and trigger
        and current["generation"] == trigger["generation"]
        and current["minute"] == trigger["minute"]
        and data["fault"]
    ):
        recommendation = (
            "Investigate the simulated fault flag and review a scoped proposal."
        )
    return f"""<section><h2>Investigation</h2><p role="status">{status}</p><p>{basis}</p>
    <p><strong>Cause unconfirmed.</strong> The flag is a candidate. Timing alone cannot establish causation.</p>
    <h3>Recommended next step</h3><p>{recommendation}</p></section>"""


def detail(data, integrity=None):
    body = f'<nav><a href="/">All incidents</a></nav><h1>Incident evidence</h1><p>Incident <code>{text(data["incident"])}</code><br>Target <code>{text(data["target"])}</code><br>Generation {text(data["generation"])} · Simulation minute {text(data["minute"])} · Fault enabled: {text(data["fault"])}</p>'
    body += investigation(data)
    body += "<h2>Incident timeline</h2>"
    for action in data["actions"]:
        body += f"<section><h2>{text(action['operation'])} · {text(action['state'])}</h2><p>Proposed at minute {text(action['minute'])} · Evidence or parent digest <code>{text(action['evidence'])}</code></p><p>Requested value: {text(action['desired'])} · Recorded prior value: {text(action['prior'])} · Applied value: {text(action['applied'])}</p><p>Approver: {text(action['approver'])}<br>Proposal: <code>{text(action['id'])}</code><br>Parent proposal: <code>{text(action['parent'])}</code><br>Proposal digest: <code>{text(action['digest'])}</code></p></section>"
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
            timeline=True,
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
    if integrity:
        body += (
            f'<script defer src="/assets/explorer.js" integrity="{integrity}"></script>'
        )
    return page("Incident evidence", body)


def protected_app(password, principal, integrity=None):
    if not password or not password.isascii() or not password.isprintable():
        raise ValueError("use a nonempty printable ASCII password")
    expected = hashlib.sha256(password.encode()).digest()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    basic = HTTPBasic(auto_error=False)

    def authenticated(auth: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
        return (
            auth is not None
            and auth.username == principal
            and secrets.compare_digest(
                hashlib.sha256(auth.password.encode()).digest(), expected
            )
        )

    forms = "'self'" if principal == "approver" else "'none'"

    script_policy = f"script-src '{integrity}'; " if integrity else ""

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
                "Referrer-Policy": "same-origin"
                if principal == "approver"
                else "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": f"default-src 'none'; {script_policy}style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action {forms}",
            }
        )
        return response

    def denied():
        return PlainTextResponse(
            f"{principal.title()} login required",
            401,
            headers={"WWW-Authenticate": 'Basic realm="AEGIS operator"'},
        )

    @app.exception_handler(psycopg.Error)
    async def database_unavailable(request: Request, exc: psycopg.Error):
        return PlainTextResponse("Simulation database unavailable", 503)

    return app, authenticated, denied


def viewer_app(password):
    asset = Path(__file__).with_name("ui") / "dist" / "explorer.js"
    bundle = asset.read_bytes() if asset.is_file() else None
    integrity = (
        "sha256-" + base64.b64encode(hashlib.sha256(bundle).digest()).decode("ascii")
        if bundle
        else None
    )
    app, authenticated, denied = protected_app(password, "viewer", integrity)

    @app.get("/assets/explorer.js")
    def explorer(ok: Annotated[bool, Depends(authenticated)]):
        if not ok:
            return denied()
        if not bundle:
            return PlainTextResponse("Unavailable", 404)
        return Response(bundle, media_type="application/javascript")

    return app, authenticated, denied, integrity


def create_app(dsn, password):
    dsn = local_socket_dsn(dsn)
    app, authenticated, denied, integrity = viewer_app(password)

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
                return detail(row[0], integrity)
        except psycopg.errors.InsufficientPrivilege:
            return PlainTextResponse("Unavailable", 404)

    return app


def guest_detail(scope, sha, rows, integrity=None):
    """Project only the display fields. Grants and signatures stay off the HTTP surface."""
    history = []
    transitions = []
    for row in rows:
        data = row["data"]
        receipt = data.get("receipt", {})
        action = data.get("grant", receipt)
        if not isinstance(action, dict):
            action = {}
        values = {
            "Proposal": action.get("proposal", data.get("proposal")),
            "Operation": action.get("operation"),
            "Parent proposal": action.get("parent"),
            "Generation": action.get("generation"),
            "Grant digest": data.get("digest", action.get("digest")),
            "Prior setting": action.get("prior", action.get("current")),
            "Requested setting": action.get("desired"),
            "Receipt time (Unix seconds)": action.get("applied_at"),
            "Applied setting": receipt.get("applied")
            if isinstance(receipt, dict)
            else None,
            "Evidence digest": action.get("evidence"),
            "Parent receipt digest": action.get("parent_receipt_sha256"),
            "Reason": data.get("reason"),
        }
        fields = "".join(
            f"<dt>{label}</dt><dd>{text(value)}</dd>"
            for label, value in values.items()
            if isinstance(value, (str, int))
        )
        windows = data.get("windows", [data["window"]] if "window" in data else [])
        if isinstance(windows, list):
            for window in windows:
                if isinstance(window, dict):
                    measures = (
                        ("start_ns", "Start (ns)"),
                        ("end_ns", "End (ns)"),
                        ("generation", "Generation"),
                        ("requests", "Requests"),
                        ("errors", "Errors"),
                        ("p95_ms", "p95 latency (ms)"),
                        ("guard", "Guard failures"),
                    )
                    fields += (
                        "<dt>Observer window</dt><dd>"
                        + ", ".join(
                            f"{label} {text(window[k])}"
                            for k, label in measures
                            if type(window.get(k)) is int
                        )
                        + (
                            f" · Source SHA-256 {text(window['sha256'])}"
                            if "sha256" in window
                            else ""
                        )
                        + "</dd>"
                    )
        transitions.append({**row, "proposal": values["Proposal"]})
        history.append(
            f"<li><strong>{text(row['event'])}</strong><dl>{fields}</dl></li>"
        )
    latest = rows[-1]
    interpretation = {
        "DISPATCH_INTENT": "Dispatch was requested. The outcome awaits a verified target receipt.",
        "RECEIPT": "The target recorded the action. Recovery awaits an independent health verdict.",
        "HEALTH_WINDOW": "The observer recorded a health window. The final verdict is pending.",
    }.get(latest["event"])
    status = f"<p>{interpretation}</p>" if interpretation else ""
    recorded = datetime.fromtimestamp(latest["at_ns"] // 10**9, tz=UTC)
    index = table(
        "Journal transitions",
        [
            ("seq", "Position"),
            ("event", "Event"),
            ("proposal", "Proposal"),
            ("hash", "Entry SHA-256"),
        ],
        transitions,
    )
    script = (
        f'<script defer src="/assets/explorer.js" integrity="{integrity}"></script>'
        if integrity
        else ""
    )
    return page(
        "Guest trial",
        f'<a href="/">Incidents</a><h1>Guest trial</h1><p>Incident {text(scope["incident"])} · Target {text(scope["target"])} · Tenant {text(scope["tenant"])}</p>'
        f"<section><h2>Latest recorded event</h2><p>{text(latest['event'])}</p>{status}"
        f"<p>Host snapshot recorded {text(recorded.isoformat(timespec='seconds'))}. Refresh after the owner publishes new evidence.</p></section>"
        f"<details><summary>Audit history and observer measurements</summary><p>Event names and verdicts come from the host journal. Observer measurements are recorded by the host.</p>{index}<h3>Event details</h3><ol>{''.join(history)}</ol><p>Snapshot SHA-256 <code>{text(sha)}</code></p></details>{script}",
        mode="Guest trial snapshot",
    )


def create_guest_app(directory, password, *, checkpoint=None):
    from research.experiments.p5.guest_view import registration, snapshot

    bound = registration(directory)
    if checkpoint is not None:
        bound["sha256"] = checkpoint
    bound["sha256"], _ = snapshot(directory, bound)
    read_lock = Lock()
    app, authenticated, denied, integrity = viewer_app(password)

    def render(ok, target=None):
        if not ok:
            return denied()
        if target is not None and str(target) != bound["target"]:
            return PlainTextResponse("Unavailable", 404)
        try:
            with read_lock:
                sha, rows = snapshot(directory, bound)
                if target is not None:
                    response = guest_detail(bound, sha, rows, integrity)
                else:
                    response = page(
                        "Incidents",
                        f'<h1>Incidents</h1><ul><li><a href="/targets/{text(bound["target"])}">Guest incident {text(bound["incident"])}</a></li></ul>',
                        mode="Guest trial snapshot",
                    )
                if registration(directory) != {**bound, "sha256": sha}:
                    raise ValueError("registration changed during rendering")
                bound["sha256"] = sha
                return response
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            return PlainTextResponse("Unavailable", 404)

    @app.get("/")
    def index(ok: Annotated[bool, Depends(authenticated)]):
        return render(ok)

    @app.get("/targets/{target}")
    def detail(target: UUID, ok: Annotated[bool, Depends(authenticated)]):
        return render(ok, target)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unresolved", action="store_true")
    parser.add_argument("--browser-review", action="store_true")
    parser.add_argument(
        "--guest-trial", type=Path, help="read an owner-registered P4 trial snapshot"
    )
    parser.add_argument(
        "--guest-checkpoint",
        help="latest trusted journal SHA-256 retained outside the viewer",
    )
    parser.add_argument(
        "--auditor-signers", type=Path, help="auditor-managed public signer list"
    )
    parser.add_argument(
        "--checkpoint-signature",
        type=Path,
        help="detached auditor signature of the checkpoint bytes",
    )
    args = parser.parse_args()
    if bool(args.auditor_signers) != bool(args.checkpoint_signature) or (
        args.auditor_signers and not args.guest_trial
    ):
        parser.error("supply both auditor files with a guest trial")

    if bool(args.guest_trial) != bool(args.guest_checkpoint):
        parser.error("--guest-trial and --guest-checkpoint must be supplied together")
    if args.guest_trial and (args.unresolved or args.browser_review):
        parser.error("guest trial viewing requires its own session")
    password = getpass("Choose a password for this temporary viewer session: ")
    if not password or not password.isascii() or not password.isprintable():
        raise ValueError("use a nonempty printable ASCII password")
    if args.guest_trial:
        if args.auditor_signers:
            from research.experiments.p5.guest_view import verify_signed_checkpoint

            verify_signed_checkpoint(
                args.guest_trial,
                args.guest_checkpoint,
                args.auditor_signers,
                args.checkpoint_signature,
            )
        app = create_guest_app(
            args.guest_trial, password, checkpoint=args.guest_checkpoint
        )
        print("Open http://127.0.0.1:8765 using viewer and your session password.")
        uvicorn.run(
            app, host="127.0.0.1", port=8765, access_log=False, proxy_headers=False
        )
        return
    reviewer = review
    if args.browser_review:
        from research.experiments.p5.consent import browser_reviewer

        secret = getpass(
            "Choose a distinct temporary approver password (12+ characters): "
        )
        if (
            len(secret) < 12
            or not secret.isascii()
            or not secret.isprintable()
            or secret == password
        ):
            raise ValueError(
                "use a distinct printable ASCII approver password of at least 12 characters"
            )
        reviewer = browser_reviewer(secret)
    with TemporaryDirectory(prefix="p5-", dir="/tmp") as folder:
        root = Path(folder) / "lab"
        initialize(root)
        control(root, "start")
        try:
            with scenario(root) as sim:
                run(sim, args.unresolved, reviewer)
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
