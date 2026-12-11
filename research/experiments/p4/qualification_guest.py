"""Networkless load probe for Apple Container. No recovery endpoint or host mounts."""

import http.client
import json
import math
import multiprocessing
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def check_guest():
    if os.getuid() != 65534 or os.getgid() != 65534:
        raise RuntimeError("unprivileged guest required")
    if [name for _, name in socket.if_nameindex()] != ["lo"]:
        raise RuntimeError("network attached")
    status = Path("/proc/self/status").read_text().splitlines()
    if any(int(row.split()[1], 16) for row in status if row.startswith("Cap")):
        raise RuntimeError("capability retained")
    if not os.statvfs("/").f_flag & os.ST_RDONLY:
        raise RuntimeError("writable root")
    if any(fs in Path("/proc/mounts").read_text() for fs in ("virtiofs", "9p")):
        raise RuntimeError("host share")
    group = Path("/sys/fs/cgroup")
    if int((group / "memory.max").read_text()) > 256 * 2**20:
        raise RuntimeError("memory cap")
    quota, period = map(int, (group / "cpu.max").read_text().split())
    if not 0 < quota <= period:
        raise RuntimeError("CPU cap")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError as err:
            if err.errno != 101:
                raise
        else:
            raise RuntimeError("egress route available")


def serve(start, ready):
    class Fixture(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/checkout":
                self.send_error(404)
                return
            elapsed = time.monotonic() - start
            # A deterministic workload fault. No mutation is available to the probe.
            time.sleep(0.025 if elapsed < 300 else 0.075)
            self.send_response(200 if elapsed < 300 else 503)
            self.end_headers()

        def log_message(self, format, *args):
            pass

    with HTTPServer(("127.0.0.1", 8764), Fixture) as service:
        ready.set()
        service.serve_forever()


def observe(start):
    for minute in range(10):
        latencies = []
        errors = 0
        for n in range(60):
            due = start + minute * 60 + n
            time.sleep(max(0, due - time.monotonic()))
            before = time.monotonic()
            if before - due > 0.9:
                raise RuntimeError("observation gap")
            client = http.client.HTTPConnection("127.0.0.1", 8764, timeout=0.8)
            try:
                client.request("GET", "/checkout")
                response = client.getresponse()
                response.read()
                errors += response.status != 200
            finally:
                client.close()
            latencies.append((time.monotonic() - before) * 1000)
        time.sleep(max(0, start + (minute + 1) * 60 - time.monotonic()))
        print(
            json.dumps(
                {
                    "minute": minute,
                    "requests": len(latencies),
                    "errors": errors,
                    "p95_ms": math.ceil(sorted(latencies)[56]),
                    "observed_epoch": time.time(),
                    "memory_peak_bytes": int(
                        Path("/sys/fs/cgroup/memory.peak").read_text()
                    ),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    check_guest()
    started = time.monotonic()
    signal = multiprocessing.Event()
    target = multiprocessing.Process(target=serve, args=(started, signal), daemon=True)
    target.start()
    if not signal.wait(2):
        raise RuntimeError("service unavailable")
    try:
        observe(started)
    finally:
        target.terminate()
        target.join(2)
