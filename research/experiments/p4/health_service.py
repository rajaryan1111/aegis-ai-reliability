"""Loopback guest workload. Reads the provisioned SQLite target with observe()."""

import argparse
import json
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

if __package__:
    from . import target_store
else:  # Standalone guest bundle.
    import target_store

PORT = 8765


def status(
    path: str, elapsed: float, generation: int, fault: bool, persistent: bool
) -> int:
    if path == "/guard":
        return 200
    if path != "/checkout":
        return 404
    if generation == 1 and elapsed < 300:
        return 200
    return 503 if fault or persistent else 200


def server(*, persistent=False, port=PORT) -> HTTPServer:
    started = None
    boot = str(uuid4())

    class Health(BaseHTTPRequestHandler):
        timeout = 1

        def do_GET(self):
            nonlocal started
            if self.path not in ("/checkout", "/guard"):
                self.send_error(404)
                return
            if started is None and self.path == "/checkout":
                started = time.monotonic()
            try:
                state = target_store.observe()
                outcome = status(
                    self.path,
                    time.monotonic() - (started or time.monotonic()),
                    state["generation"],
                    bool(state["fault"]),
                    persistent,
                )
            except (OSError, sqlite3.Error, TypeError):
                self.send_error(503, "target unavailable")
                return
            time.sleep(
                0.005 if self.path == "/guard" else 0.075 if outcome == 503 else 0.025
            )
            body = json.dumps(
                {
                    **{
                        key: state[key]
                        for key in ("tenant", "target", "incident", "generation")
                    },
                    "boot": boot,
                    "path": self.path,
                    "source_ns": time.time_ns(),
                }
            ).encode()
            self.send_response(outcome)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    return HTTPServer(("127.0.0.1", port), Health)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--persistent", action="store_true")
    with server(persistent=parser.parse_args().persistent) as workload:
        workload.serve_forever()
