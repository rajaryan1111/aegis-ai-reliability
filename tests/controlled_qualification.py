"""Opt-in ten-minute loopback test. Never signs for an enrolled guest."""

import base64
import json
import os
import time
from hashlib import sha256
from pathlib import Path
from threading import Event, Thread

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import read_private
from research.experiments.p4 import (
    health_probe,
    health_service,
    observer_attestation,
    target_store,
)
from research.experiments.p4 import (
    live_approval as live,
)
from research.experiments.stack.sustain import resources

pytest_plugins = ["test_live_approval"]


def test_http_fixture(rig, monkeypatch):
    assert os.environ.get("AEGIS_FIXTURE_CLOCK") == "real"
    g, j = rig.guest, rig.journal
    assert target_store.DATABASE == g.directory / "fixture.sqlite3"
    assert rig.key == g.directory / "disposable-test-key"
    monkeypatch.setattr(target_store, "time", time)
    monkeypatch.setattr(live, "time", time)
    root = Path.home() / "AEGIS-private" / "completion-fixture"
    a = Archive.create(root)
    a.write("plan", {"mode": "disposable test signer only", "scope": g.scope})
    stats: list[dict] = []
    done, stop = Event(), Event()
    watchdog = Thread(target=resources, args=(done, stop, g.directory, stats))
    history = []
    files = {}
    began = time.monotonic()

    def preserve(name, raw):
        files[name] = sha256(raw).hexdigest()
        write_private(a.directory / name, raw)

    with health_service.server(port=0) as server:

        def fetch(path):
            if stop.is_set() or time.monotonic() - began > 780:
                raise TimeoutError("fixture budget")
            return health_probe.fetch(path, server.server_port)

        def windows(count):
            for full in health_probe.windows(count, read=fetch):
                raw = live.canonical(full)
                summary = {k: v for k, v in full.items() if k != "samples"}
                summary["sha256"] = live.digest(raw)
                history.append(summary)
                preserve(f"minute-{len(history):02}", raw)
                print(
                    "HTTP window",
                    len(history),
                    summary["errors"],
                    summary["p95_ms"],
                    flush=True,
                )
                yield full

        def verdict(data, selected, state, reason):
            grant = data["grant"]
            observed = observer_attestation.evaluate(
                grant, g.observe(grant["proposal"]), grant, history, time.time_ns()
            )
            assert observed == (state, reason, selected)
            return {"fixture": True, "verdict": state, "reason": reason}

        monkeypatch.setattr(g, "start_windows", windows)
        monkeypatch.setattr(g, "verdict", verdict)
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        watchdog.start()
        try:
            data = live.propose(g, j)
            grant = data["grant"]
            assert grant["operation"] == "set_demo_fault" and g.dispatches == 0
            assert (
                data["windows"][-1]["errors"] > 0 and data["windows"][-1]["guard"] == 0
            )
            receipt = live.approve(g, j, data, rig.key)
            assert receipt == g.observe(grant["proposal"]) and g.dispatches == 1
            reopened = live.Journal(g.directory, g.scope)
            assert live.observe_outcome(g, reopened, data) == "RESOLVED"
            assert (
                live.observe_outcome(g, live.Journal(g.directory, g.scope), data)
                == "RESOLVED"
            )
            assert g.dispatches == 1
            assert reopened.control is not None
            raw, sig = reopened.control.packet(grant["proposal"])
            public = target_store.SIGNERS.read_text().split(" ", 1)[1].strip()
            assert raw == live.canonical(grant)
            live.verify_signature(raw, sig, public, g.directory)
            preserve("journal", live.canonical({"rows": reopened.rows}))
            preserve(
                "approval",
                live.canonical(
                    {"public": public, "signature": base64.b64encode(sig).decode()}
                ),
            )
        except BaseException as exc:
            a.write("failure", {"error": type(exc).__name__, "files": files})
            raise
        finally:
            server.shutdown()
            thread.join()
            done.set()
            watchdog.join()
    for i in range(0, len(stats), 100):
        preserve(f"resources-{i}", json.dumps(stats[i : i + 100]).encode())
    a.write(
        "receipt",
        {"files": files, "seconds": time.monotonic() - began, "receipt": receipt},
    )
    restored = Archive.open(root, a.id)
    for name, digest in restored.read("receipt")["files"].items():
        assert live.digest(read_private(restored.directory / name)) == digest
    assert not stop.is_set()
