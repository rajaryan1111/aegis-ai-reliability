"""Ephemeral authenticated read-only projection. No filesystem or query API."""

import hmac
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

from aegis.live.archive import write_private
from aegis.partitions import canonical

UI = Path(__file__).with_name("ui")
P5 = UI.parents[2] / "research/experiments/p5/ui"
ASSETS = {
    "/": (UI / "index.html", "text/html"),
    "/console.css": (P5 / "console.css", "text/css"),
    "/live.css": (UI / "live.css", "text/css"),
    "/live.js": (UI / "live.js", "text/javascript"),
}
LIFETIME = 900


class _Local(HTTPServer):
    def get_request(self):
        client, address = super().get_request()
        client.settimeout(2)
        return client, address

    def handle_error(self, request, client_address):
        # Disconnects must never write client data or request headers to logs.
        # BaseServer calls shutdown_request after this handler.
        return


class Viewer:
    def __init__(self, directory: Path):
        self.code_path = directory / ("viewer-" + secrets.token_hex(8))
        code = secrets.token_urlsafe(24)
        self._response = canonical({"mode": "collecting", "packets": []})
        viewer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def reply(self, status: int, body: bytes = b"", mime: str = "text/plain"):
                self.send_response(status)
                self.send_header("Cache-Control", "private, no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'none'; connect-src 'self'; style-src 'self'; "
                    "script-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
                )
                self.send_header("Content-Type", mime + "; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                host = f"127.0.0.1:{viewer.port}"
                if (
                    self.headers.get_all("Host") != [host]
                    or self.headers.get_all("Origin", [])
                    not in ([], ["http://" + host])
                    or self.headers.get("Sec-Fetch-Site")
                    not in (None, "none", "same-origin")
                ):
                    return self.reply(403)
                if self.path == "/packets":
                    auth = self.headers.get_all("Authorization", [])
                    if (
                        time.monotonic() >= viewer.expires
                        or len(auth) != 1
                        or not hmac.compare_digest(
                            auth[0].encode(), ("Bearer " + code).encode()
                        )
                    ):
                        return self.reply(401)
                    return self.reply(200, viewer._response, "application/json")
                if self.path in ASSETS:
                    path, mime = ASSETS[self.path]
                    return self.reply(200, path.read_bytes(), mime)
                return self.reply(404)

            def do_POST(self):
                self.reply(405)

            do_DELETE = do_PUT = do_PATCH = do_POST

        self._server = _Local(("127.0.0.1", 0), Handler)
        self.port = self._server.server_port
        self.expires = time.monotonic() + LIFETIME
        self._thread = Thread(target=self._server.serve_forever, args=(0.1,))
        try:
            write_private(self.code_path, code.encode())
        except BaseException:
            self._server.server_close()
            raise

    def update(self, mode: str, packets: list[dict]):
        if mode not in ("collecting", "interrupted", "recorded") or len(packets) > 24:
            raise ValueError("projection")
        self._response = canonical({"mode": mode, "packets": packets})

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self.code_path.unlink(missing_ok=True)
        self._server.shutdown()
        self._thread.join()
        self._server.server_close()
