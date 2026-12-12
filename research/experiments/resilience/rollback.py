"""Rehearse switching the seven-file release locally. No alias or network changes."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic

FILES = (
    "index.html",
    "console.css",
    "replay.js",
    "api/replay.py",
    "vercel.json",
    "aegis/__init__.py",
    "aegis/detection.py",
)
PREVIOUS = "913b4935f348a280d447c3f1b073e4048b32691f"
PROBE = """
import sys, json
sys.path.insert(0,'.')
from api.replay import app
for query in ('ready=1','health=1','case=checkout&step=8','case=cart&step=7','case=steady&step=12'):
    status=[]
    body=b''.join(app({'REQUEST_METHOD':'GET','QUERY_STRING':query},lambda s,h:status.append(s)))
    if status!=['200 OK']:
        raise ValueError('probe failed')
    print(json.dumps(json.loads(body),sort_keys=True))
"""


def stage(root, revision):
    root.mkdir(mode=0o700)
    for name in FILES:
        path = (
            name if name.startswith("aegis/") else "research/experiments/p5/ui/" + name
        )
        body = subprocess.check_output(["git", "show", f"{revision}:{path}"])
        out = root / name
        out.parent.mkdir(exist_ok=True)
        out.write_bytes(body)
    return {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in FILES
    }


def activate(folder, manifest):
    if {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()} != set(
        FILES
    ):
        raise ValueError("release file mismatch")
    for name in FILES:
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != manifest[name]:
            raise ValueError("release content mismatch")
    return subprocess.check_output(
        [sys.executable, "-I", "-B", "-S", "-c", PROBE],
        cwd=folder,
        env={"LC_ALL": "C"},
        timeout=10,
    )


def drill():
    with tempfile.TemporaryDirectory() as directory:
        old, new = Path(directory) / "previous", Path(directory) / "candidate"
        known = stage(old, PREVIOUS)
        current = stage(new, "HEAD")
        expected = activate(old, known)
        if expected != activate(new, current):
            raise ValueError("incompatible candidate")
        (new / "api/replay.py").write_bytes(b"simulated incomplete release")
        start = monotonic()
        try:
            activate(new, current)
        except ValueError as error:
            if str(error) != "release content mismatch":
                raise
        else:
            raise ValueError("corruption missed")
        if activate(old, known) != expected:
            raise ValueError("rollback failed")
        print(
            json.dumps(
                {
                    "rollback_ms": round((monotonic() - start) * 1000, 2),
                    "probes": 5,
                    "rejected_bad_candidate": True,
                }
            )
        )


if __name__ == "__main__":
    os.umask(0o077)
    drill()
