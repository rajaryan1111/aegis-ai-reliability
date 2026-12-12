"""Loopback-only lifecycle qualification. This is a test authority, never a proxy service."""

import json
import os
import secrets
import ssl
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import replace
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.parse import urlencode

from aegis.live.archive import Archive, write_private
from aegis.live.session import Session, restore, source_id
from aegis.live.sources import Config, fetch
from aegis.live.sources.prometheus import RULES
from aegis.live.sources.transport import MAX_BYTES
from research.experiments.diagnostics.capture import traffic
from research.experiments.stack.demo import PROM, check
from research.experiments.stack.monitor import HOST, MAP, Monitor, gauges
from research.experiments.stack.sustain import resources, wait_up


class Policy:
    def __init__(self):
        self.active: dict[str, tuple[float, bool]] = {}
        self.calls = 0
        self.forwarded = 0
        self.mode = "ok"

    def issue(self, seconds: float = 90, read=True):
        token = secrets.token_hex(32)
        self.active[token] = (time.monotonic() + seconds, read)
        return token

    def check(self, header):
        self.calls += 1
        entry = (
            self.active.get(header.removeprefix("Bearer "))
            if header.startswith("Bearer ")
            else None
        )
        if not entry or time.monotonic() >= entry[0]:
            return 401
        return 200 if entry[1] else 403


@contextmanager
def authority(m: Monitor, policy: Policy, allowed: str, tls=None):
    class Handler(BaseHTTPRequestHandler):
        timeout = 2

        def log_message(self, format, *args):
            pass

        def reply(self, status, data=b""):
            self.send_response(status)
            if status == 302:
                self.send_header("Location", m.origin + allowed)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            self.reply(405)

        def do_GET(self):
            status = policy.check(self.headers.get("Authorization", ""))
            if status != 200 or self.path != allowed:
                return self.reply(status if status != 200 else 403)
            if policy.mode == "redirect":
                return self.reply(302)
            if policy.mode == "limit":
                return self.reply(429)
            if policy.mode == "down":
                return self.reply(503)
            client = HTTPConnection(HOST, m.port, timeout=1)
            try:
                policy.forwarded += 1
                client.request("GET", allowed)
                reply = client.getresponse()
                body = reply.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    return self.reply(502)
                self.reply(reply.status, body)
            finally:
                client.close()

    class Server(HTTPServer):
        def get_request(self):
            conn, addr = super().get_request()
            conn.settimeout(2)
            return (tls.wrap_socket(conn, server_side=True) if tls else conn), addr

    with Server((HOST, 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def exercise(m: Monitor, folder: Path, a: Archive):
    wait_up(m)
    _, _, current, switch = traffic({"family": "quiet", "v2": list(range(0, 16, 2))})
    m.body = gauges(current, 32)
    time.sleep(2)
    start, end = switch // 10**9, int(time.time())
    services = "|".join(k.replace(".", "[.]") for k in sorted(MAP))
    selector = '{__name__=~"' + "|".join(RULES) + '",service=~"' + services + '"}'
    allowed = "/api/v1/query_range?" + urlencode(
        {
            "query": selector,
            "start": start,
            "end": end,
            "step": 1,
            "timeout": "1s",
            "limit": 49,
        }
    )
    path = folder / "reader"
    policy = Policy()
    log = {}

    def activate(token):
        tmp = folder / "next"
        write_private(tmp, token.encode())
        os.replace(tmp, path)

    def probe(label, cfg, expected, calls=1):
        n = policy.calls
        begin = time.monotonic()
        data = fetch(cfg, start, end)
        span = time.monotonic() - begin
        result = data["prometheus"]
        if result["status"] != expected or policy.calls - n != calls or span > 4.2:
            raise ValueError((label, result["status"], policy.calls - n))
        if len(result["rows"]) != (4 if expected == "ok" else 0):
            raise ValueError("wrong count")
        log[label] = [expected, calls, round(span * 1000, 2)]
        return data

    with authority(m, policy, allowed) as port:
        cfg = Config(
            f"http://{HOST}:{port}",
            MAP,
            step_s=1,
            fresh_s=60,
            prometheus_token_file=str(path),
        )
        first = policy.issue()
        activate(first)
        data = probe("initial", cfg, "ok")
        session = Session(a, source_id(cfg))
        session.append(data, start, end, time.time_ns(), 1, 1)
        session.seal()
        second = policy.issue()
        activate(second)
        probe("rotation", cfg, "ok")
        del policy.active[first]
        activate(first)
        probe("revoked", cfg, "denied")
        short = policy.issue(0.15)
        activate(short)
        time.sleep(0.2)
        probe("expired", cfg, "denied")
        restricted = policy.issue(read=False)
        activate(restricted)
        probe("permission", cfg, "denied")
        activate("invalid-test-file")
        path.chmod(0o644)
        try:
            probe("file", cfg, "denied", 0)
        finally:
            path.chmod(0o600)
            activate(second)
        for mode, status, ncalls in (
            ("redirect", "invalid", 1),
            ("limit", "unavailable", 1),
            ("down", "unavailable", 2),
        ):
            policy.mode = mode
            probe(mode, cfg, status, ncalls)
        policy.mode = "ok"
        client = HTTPConnection(HOST, port, timeout=1)
        try:
            client.request(
                "POST", allowed, headers={"Authorization": "Bearer " + second}
            )
            if client.getresponse().status != 405:
                raise ValueError("write permitted")
        finally:
            client.close()
        probe("recovered", cfg, "ok")
        if policy.forwarded != 3:
            raise ValueError("unexpected upstream query")

    probe("offline", cfg, "unavailable", 0)
    with authority(m, policy, allowed) as changed:
        moved = replace(cfg, prometheus=f"http://{HOST}:{changed}")
        probe("moved", moved, "ok")
        try:
            restore(a, source_id(moved))
        except ValueError:
            pass
        else:
            raise ValueError("cross-scope history")
    key, crt = folder / "key", folder / "cert"
    subprocess.run(
        [
            "/usr/bin/openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-keyout",
            str(key),
            "-out",
            str(crt),
            "-subj",
            "/CN=localhost",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=10,
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt, key)
    with authority(m, policy, allowed, ctx) as secure:
        probe(
            "untrusted_cert",
            replace(cfg, prometheus=f"https://{HOST}:{secure}"),
            "denied",
            0,
        )
    if len(restore(a, source_id(cfg))) != 1:
        raise ValueError("replay")
    for f in a.directory.iterdir():
        if any(
            token.encode() in f.read_bytes()
            for token in [first, second, restricted, short]
        ):
            raise ValueError("secret in saved data")
    return {
        "checks": log,
        "forwarded": policy.forwarded,
        "write": "denied",
        "wrong_scope": "denied",
        "receipts": "redacted",
    }


def run(binary: Path, root: Path):
    if os.geteuid() == 0 or sys.platform != "darwin":
        raise ValueError("unprivileged Darwin only")
    os.umask(0o077)
    check(binary, PROM)
    a = Archive.create(root)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        done, stop = Event(), Event()
        stats = []
        thread = Thread(target=resources, args=(done, stop, folder, stats))
        thread.start()
        try:
            with Monitor(binary, folder / "monitor").running() as m:
                report = exercise(m, folder, a)
        finally:
            done.set()
            thread.join()
        if stop.is_set():
            raise RuntimeError("resource stop")
        a.write("scores", {"results": report, "resources": stats})
        print(json.dumps(a.read("scores")))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
