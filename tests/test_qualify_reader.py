"""Exercise the reader's administrative handoff against owned HTTP peers."""

import json
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import pytest
import test_sources

from scripts.qualify_reader import qualify, register, verify


@contextmanager
def peer():
    audit = {"calls": 0, "allowed": "initial", "status": 200, "age": 0}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            audit["calls"] += 1
            query = urlsplit(self.path)
            assert query.path == test_sources.PROM
            end = int(parse_qs(query.query)["end"][0])
            code = audit["status"]
            if self.headers.get("Authorization") != "Bearer " + audit["allowed"]:
                code = 403
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if code == 200:
                matrix = test_sources.matrix()
                for row in matrix["data"]["result"]:
                    row["values"][0][0] = end
                    if row["metric"]["__name__"] == "aegis_observed_seconds":
                        row["values"][0][1] = str(end - audit["age"])
                self.wfile.write(json.dumps(matrix).encode())

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", audit
        finally:
            server.shutdown()
            thread.join()


def setup_source(folder: Path, name, origin):
    token = folder / (name + "-token")
    token.write_text("initial")
    token.chmod(0o600)
    config = folder / (name + ".json")
    test_sources.configure(
        config,
        {
            "prometheus": origin,
            "prometheus_token_file": str(token),
            "services": {"pay": "checkout"},
            "step_s": 1,
        },
    )
    return config, token


def test_qualification_lifecycle(tmp_path, monkeypatch):
    folder = tmp_path.resolve()
    root = folder / "study"
    with peer() as (one, first), peer() as (two, second):
        cfg, key = setup_source(folder, "primary", one)
        moved, new_key = setup_source(folder, "changed", two)
        register(root, cfg, moved)
        with pytest.raises(ValueError):
            qualify(root, "read", moved)
        assert second["calls"] == 0
        with pytest.raises(ValueError):
            qualify(root, "rotate", cfg)
        assert qualify(root, "read", cfg) == "ok"
        with pytest.raises(ValueError):
            qualify(root, "rotate", cfg)
        first["allowed"] = "replacement"
        key.write_text("replacement")
        assert qualify(root, "rotate", cfg) == "ok"
        key.write_text("initial")
        assert qualify(root, "revoke", cfg) == "denied"
        key.write_text("no-grant")
        assert qualify(root, "restricted", cfg) == "denied"
        key.write_text("replacement")
        first["status"] = 503
        assert qualify(root, "offline", cfg) == "unavailable"
        first["status"] = 200
        later = time.time() + 2
        monkeypatch.setattr(time, "time", lambda: later)
        assert qualify(root, "recover", cfg) == "ok"
        with pytest.raises(ValueError):
            qualify(root, "move", moved)
        assert second["calls"] == 0
        second["allowed"] = "fresh-grant"
        new_key.write_text("fresh-grant")
        assert qualify(root, "move", moved) == "ok"
        assert first["calls"] == 7 and second["calls"] == 1
        summary = json.dumps(verify(root))
        assert "denied" in summary and "unavailable" in summary
        for private in (
            one,
            two,
            str(folder),
            "replacement",
            "no-grant",
            "fresh-grant",
            "initial",
        ):
            assert private not in summary
            assert all(
                private.encode() not in p.read_bytes()
                for p in root.rglob("*")
                if p.is_file()
            )
        (receipt,) = root.glob("*/rotate")
        receipt.write_bytes(receipt.read_bytes() + b"!")
        with pytest.raises(ValueError):
            verify(root)


def test_stale_fails_and_cannot_be_overwritten(tmp_path):
    folder = tmp_path.resolve()
    root = folder / "study"
    with peer() as (one, first), peer() as (two, _):
        cfg, _ = setup_source(folder, "primary", one)
        moved, _ = setup_source(folder, "changed", two)
        with pytest.raises(ValueError):
            register(root, cfg, cfg)
        register(root, cfg, moved)
        first["age"] = 40
        assert qualify(root, "read", cfg) == "stale"
        with pytest.raises(ValueError):
            qualify(root, "read", cfg)
        with pytest.raises(ValueError):
            verify(root)
        assert first["calls"] == 1
