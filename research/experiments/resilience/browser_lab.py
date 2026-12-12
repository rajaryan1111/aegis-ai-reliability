"""Serve only synthetic assets and the real replay app on an ephemeral loopback port."""

import json
import subprocess
import tempfile
from pathlib import Path
from threading import Thread
from wsgiref.simple_server import make_server

from research.experiments.p5.ui.api.replay import app

LAB = Path(__file__).resolve().parent / "browser"
UI = LAB.parents[1] / "p5/ui"
MIME = {
    "index.html": "text/html",
    "console.css": "text/css",
    "replay.js": "text/javascript",
}


def handler(env, start):
    path = env["PATH_INFO"]
    if path == "/api/replay":
        return app(env, start)
    name = path[1:] or "index.html"
    if name not in MIME:
        start("404 Not Found", [("Content-Type", "text/plain")])
        return [b"Not found"]
    policy = json.loads((UI / "vercel.json").read_text())["headers"][0]["headers"]
    start(
        "200 OK",
        [
            ("Content-Type", MIME[name] + "; charset=utf-8"),
            *((h["key"], h["value"]) for h in policy),
        ],
    )
    return [(UI / name).read_bytes()]


def audit():
    with (
        make_server("127.0.0.1", 0, handler) as server,
        tempfile.TemporaryDirectory() as folder,
    ):
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        path = Path(folder) / "lab.json"
        try:
            subprocess.run(
                [
                    str(LAB / "node_modules/.bin/lighthouse"),
                    f"http://127.0.0.1:{server.server_port}/?case=checkout&step=8",
                    "--chrome-flags=--headless",
                    "--quiet",
                    "--output=json",
                    f"--output-path={path}",
                    "--only-categories=performance,accessibility,best-practices",
                ],
                check=True,
                timeout=150,
            )
        finally:
            server.shutdown()
            thread.join(timeout=5)
        data = json.loads(path.read_bytes())
        scores = {k: v["score"] for k, v in data["categories"].items()}
        audits = data["audits"]
        for key in ("largest-contentful-paint", "cumulative-layout-shift"):
            scores[key] = audits[key]["numericValue"]
        print("LH_RESULT", data["lighthouseVersion"], json.dumps(scores))
        print("LH_AUDIT", sorted(k for k, v in audits.items() if v.get("score") == 0))
        if not any(
            r.get("url", "").find("/api/replay?") >= 0 and r["statusCode"] == 200
            for r in audits["network-requests"]["details"]["items"]
        ):
            raise ValueError("replay fetch missing")
        if scores["accessibility"] < 0.95:
            raise ValueError("accessibility regression")


if __name__ == "__main__":
    audit()
