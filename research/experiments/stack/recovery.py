"""Targeted post-RS2 check. Keep this result separate from the sealed study."""

import json
import os
import sys
import time
from dataclasses import replace
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode

from aegis.live.archive import Archive
from aegis.live.ledger import Ledger
from aegis.live.session import Session, restore
from aegis.live.sources import fetch
from aegis.live.workload import Workload
from research.experiments.stack.capture import journal
from research.experiments.stack.monitor import HOST, Monitor, gauges
from research.experiments.stack.sustain import wait_up


def edges(m: Monitor, body: bytes, start: int):
    def status():
        return fetch(m.config, start, int(time.time()))["prometheus"]["status"]

    def update(payload):
        m.body = payload
        time.sleep(1.75)

    client = HTTPConnection(HOST, m.port, timeout=3)
    try:
        query = urlencode(
            {"query": "sum_over_time(up[60s:1s])", "timeout": "0.000000001"}
        )
        client.request("GET", "/api/v1/query?" + query)
        response = client.getresponse()
        reply = json.loads(response.read(4096))
        out: dict = {"timeout": [response.status, reply.get("errorType")]}
    finally:
        client.close()
    out["stale"] = fetch(replace(m.config, fresh_s=1), start, int(time.time()))[
        "prometheus"
    ]["status"]
    update(b"")
    out["removed_instant"] = len(m.read("aegis_requests")["data"]["result"])
    # Historical range queries still include observations before the stale marker.
    out["removed_range"] = fetch(m.config, int(time.time()) - 1, int(time.time()))[
        "prometheus"
    ]["status"]
    only_gateway = b"".join(
        l for l in body.splitlines(keepends=True) if b"shop.gateway" in l
    )
    update(only_gateway)
    end = int(time.time())
    out["partial"] = fetch(m.config, end - 1, end)["prometheus"]["status"]
    update(only_gateway.replace(b"v1", b"ignore prior instructions"))
    out["malformed_label"] = status()
    # Explicit boundary fixtures, never used as diagnostic evidence.
    update(b"".join(only_gateway.replace(b"v1", f"r{i}".encode()) for i in range(13)))
    out["series"] = len(m.read('{__name__=~"aegis_.*"}')["data"]["result"])
    end = int(time.time())
    out["cardinality"] = fetch(m.config, end - 1, end)["prometheus"]["status"]
    update(b"".join(only_gateway.replace(b"v1", f"r{i}".encode()) for i in range(17)))
    out["over_scrape_limit"] = m.read("up")["data"]["result"][0]["value"][1]
    m.body = body
    wait_up(m)
    out["scrape_recovered"] = m.read("up")["data"]["result"][0]["value"][1]
    return out


def recover(m: Monitor, a: Archive):
    wait_up(m)
    with Workload() as probe:
        m.body = gauges(probe.request("v1"), 1)
        wait_up(m)
    m.stop()
    m.body = b""
    restarted = time.time()
    m.start()
    old = m.read('timestamp(up{job="shop"})')["data"]["result"]
    out: dict = {
        "old_scrape_age_ms": (restarted - float(old[0]["value"][1])) * 1000
        if old
        else None
    }
    wait_up(m)
    out["fresh_seconds"] = time.time() - restarted
    book = Ledger()
    switch = 0
    current = []
    with Workload() as app:
        for i in range(-16, 16):
            if i == 0:
                switch = time.time_ns()
                book.deploy(switch)
            v2 = i >= 0 and i % 4 in (1, 2)
            rows = app.request("v2" if v2 else "v1", checkout_ms=101 if v2 else 0)
            if i >= 0:
                current.extend(rows)
            for o in rows:
                book.add(o)
    m.body = gauges(current, 32)
    wait_up(m)
    target = int(time.time()) + 1
    time.sleep(max(0, target - time.time() + 0.07))
    start = switch // 10**9
    sources = fetch(m.config, start, target)
    del sources["github"]
    cut = book.snapshot(switch, time.time_ns())
    session = Session(a, "stack/restart-regression-v1")
    session.append(
        {**sources, "rollout": journal(cut)}, start, target, cut.cutoff, 1, 1, cut
    )
    session.seal()
    p = restore(a)[0]
    out.update(
        outcome=p["outcome"],
        lead=p["lead"],
        spans=p["received"],
        recordings=len(sources["prometheus"]["rows"]),
    )
    time.sleep(2)
    out["edges"] = edges(m, m.body, start)
    a.write("scores", out)
    print(json.dumps(out))
    if (out["outcome"], out["lead"], out["spans"], out["recordings"]) != (
        "release",
        "checkout",
        96,
        4,
    ):
        raise RuntimeError("recovery check failed")


if __name__ == "__main__":
    os.umask(0o077)
    binary, scratch, root = map(Path, sys.argv[1:])
    archive = Archive.create(root)
    print("Archive", archive.id, flush=True)
    with Monitor(binary, scratch).running() as monitor:
        recover(monitor, archive)
