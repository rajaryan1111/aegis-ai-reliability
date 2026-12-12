"""An owned API compatibility peer, not an installation of Prometheus or GitHub."""

import hmac
import json
import secrets
import time
from collections import defaultdict
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from aegis.live.archive import write_private
from aegis.live.ledger import SERVICES, Snapshot
from aegis.live.measures import groups, latency
from aegis.live.sources import fetch, load_config

REPO = "owned/sample"
PATH = f"/repos/{REPO}/deployments"
CODE = "cbec674ec9d823f0f8cda835d5bf491319305dde"


class _BoundedPeer(HTTPServer):
    def get_request(self):
        client, address = super().get_request()
        client.settimeout(1)
        return client, address

    def handle_error(self, request, client_address):
        # Never log request headers, paths or malformed payloads.
        return


def recording(cut: Snapshot, tick: int, stale: bool):
    by_revision = defaultdict(list)
    for samples in groups(cut)[1].values():
        for o in samples:
            by_revision[o.service, o.revision].append(o)
    result = []
    for (service, revision), rows in by_revision.items():
        last = max(r.event_ns + r.duration_ns for r in rows) / 1e9
        for name, value in (
            ("requests", len(rows)),
            ("errors", sum(r.error for r in rows)),
            ("latency_seconds", latency(rows) / 1000),
            ("observed_seconds", last - (45 if stale else 0)),
        ):
            labels = {
                "__name__": "aegis_" + name,
                "service": service,
                "revision": revision,
            }
            result.append({"metric": labels, "values": [[tick, str(value)]]})
    return {"status": "success", "data": {"resultType": "matrix", "result": result}}


def pull(cut: Snapshot, condition: str, directory: Path) -> tuple[dict, int, int]:
    """Record source times honestly. Wait for the next whole evaluation second."""
    tick = int(time.time()) + 1
    time.sleep(max(0, tick - time.time()))
    matrix = recording(cut, tick, condition == "stale")
    stamp = datetime.fromtimestamp(cut.boundary // 10**9, UTC).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    marker = {
        "id": 71,
        "environment": "lab",
        "created_at": stamp,
        "sha": CODE,
        "ref": "v9" if condition == "incorrect" else "v2",
    }
    status = {"id": 72, "state": "success", "created_at": stamp, "environment": "lab"}
    token = secrets.token_hex(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            params = parse_qs(url.query)
            if not hmac.compare_digest(
                self.headers.get("Authorization", "").encode(),
                ("Bearer " + token).encode(),
            ):
                self.send_error(403)
                return
            if (
                url.path == "/api/v1/query_range"
                and params.get("end") == [str(tick)]
                and "query" in params
            ):
                if condition == "outage":
                    self.send_error(503)
                    return
                body = matrix
            elif url.path == PATH and params.get("environment") == ["lab"]:
                body = [marker]
            elif url.path == PATH + "/71/statuses":
                body = [] if condition == "incomplete" else [status]
            else:
                self.send_error(404)
                return
            raw = json.dumps(body, allow_nan=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with (
        TemporaryDirectory(dir=directory) as scratch,
        _BoundedPeer(("127.0.0.1", 0), Handler) as server,
    ):
        origin = f"http://127.0.0.1:{server.server_port}"
        key = Path(scratch) / "read"
        write_private(key, token.encode())
        path = Path(scratch) / "lab.json"
        write_private(
            path,
            json.dumps(
                {
                    "prometheus": origin,
                    "github": origin,
                    "repository": REPO,
                    "environment": "lab",
                    "service": "checkout",
                    "step_s": 1,
                    "prometheus_token_file": str(key),
                    "github_token_file": str(key),
                    "services": {s: s for s in SERVICES},
                }
            ).encode(),
        )
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            start = tick - 60
            return fetch(load_config(path), start, tick), start, tick
        finally:
            server.shutdown()
            thread.join()
