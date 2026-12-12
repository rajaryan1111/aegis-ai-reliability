"""Owned exporter and private, ephemeral Prometheus process for qualification."""

import secrets
import socket
import subprocess
import time
from collections import defaultdict
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

from aegis.live.ledger import SERVICES, Observation
from aegis.live.measures import latency
from aegis.live.sources import Config
from aegis.live.sources.transport import SourceError, get

HOST = "127.0.0.1"
MAP = {"shop." + service: service for service in SERVICES}


def gauges(rows: list[Observation], counter: int) -> bytes:
    buckets = defaultdict(list)
    for o in rows:
        o.validate(time.time_ns())
        buckets[o.service, o.revision].append(o)
    lines = ["# TYPE orders_total counter", f"orders_total {counter}"]
    for (service, revision), samples in buckets.items():
        labels = f'service="shop.{service}",revision="{revision}"'
        for key, value in (
            ("requests", len(samples)),
            ("errors", sum(o.error for o in samples)),
            ("latency_seconds", latency(samples) / 1000),
            (
                "observed_seconds",
                max(o.event_ns + o.duration_ns for o in samples) / 1e9,
            ),
        ):
            lines.append(f"aegis_{key}{{{labels}}} {value}")
    return ("\n".join(lines) + "\n").encode("ascii")


def free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


class Monitor:
    def __init__(self, binary: Path, directory: Path):
        self.binary = binary.resolve(strict=True)
        self.root = directory.resolve()
        self.root.mkdir(mode=0o700)
        self.port = free_port()
        self.origin = f"http://{HOST}:{self.port}"
        self.config = Config(self.origin, MAP, step_s=1, fresh_s=10)
        self.body = b""
        self.server: subprocess.Popen | None = None

    def read(self, query: str, timeout="1s"):
        return get(
            self.origin,
            "/api/v1/query",
            {"query": query, "timeout": timeout},
            None,
            time.monotonic() + 3,
        )

    def stop(self):
        if self.server is not None:
            if self.server.poll() is None:
                self.server.terminate()
                try:
                    self.server.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    self.server.kill()
                    self.server.wait(timeout=3)
                    raise
            self.server = None

    def start(self):
        if self.server:
            raise RuntimeError("monitor already active")
        with (self.root / "prom.log").open("ab") as log:
            self.server = subprocess.Popen(
                [
                    str(self.binary),
                    f"--web.listen-address={HOST}:{self.port}",
                    "--config.file=prom.yml",
                    "--storage.tsdb.path=data",
                    "--storage.tsdb.retention.time=2h",
                    "--storage.tsdb.retention.size=128MB",
                    "--query.max-samples=20000",
                    "--query.max-concurrency=2",
                    "--web.max-connections=16",
                    "--query.timeout=3s",
                ],
                cwd=self.root,
                env={"GOMAXPROCS": "1", "GOMEMLIMIT": "220MiB"},
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        for _ in range(100):
            if self.server.poll() is not None:
                raise RuntimeError("Prometheus exited. Check the private log.")
            with socket.socket() as sock:
                sock.settimeout(0.1)
                if sock.connect_ex((HOST, self.port)) == 0:
                    try:
                        if self.read("vector(1)")["status"] == "success":
                            return
                    except (ValueError, OSError, RuntimeError, SourceError):
                        pass
            time.sleep(0.1)
        raise TimeoutError("monitor readiness")

    @contextmanager
    def running(self):
        token = secrets.token_hex(32)
        monitor = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 1

            def do_GET(self):
                if self.path != "/metrics" or not secrets.compare_digest(
                    self.headers.get("Authorization", "").encode("latin1"),
                    ("Bearer " + token).encode(),
                ):
                    self.send_error(403)
                    return
                payload = monitor.body
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format, *args):
                pass

        with HTTPServer((HOST, 0), Handler) as exporter:
            private = self.root / "scrape-key"
            private.write_text(token)
            private.chmod(0o600)
            (self.root / "prom.yml").write_text(f"""global:
  scrape_interval: 500ms
  scrape_timeout: 350ms
scrape_configs:
  - job_name: shop
    sample_limit: 64
    label_limit: 8
    body_size_limit: 32KB
    authorization:
      credentials_file: scrape-key
    static_configs:
      - targets: ["127.0.0.1:{exporter.server_port}"]
""")
            thread = Thread(target=exporter.serve_forever, args=(0.1,))
            thread.start()
            try:
                self.start()
                yield self
            finally:
                self.stop()
                exporter.shutdown()
                thread.join()
                private.unlink(missing_ok=True)
