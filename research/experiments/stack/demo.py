"""Unscored local walkthrough. No repository writes, remote telemetry or deployment calls."""

import argparse
import os
import secrets
import shutil
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from hashlib import file_digest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from aegis.live.__main__ import ROOT
from aegis.live.archive import Archive, write_private
from aegis.live.session import restore
from aegis.live.viewer import Viewer
from research.experiments.stack.capture import collect
from research.experiments.stack.dashboard import provision, settings
from research.experiments.stack.monitor import HOST, Monitor, free_port
from research.experiments.stack.sustain import resources

PROM = "813cc2a4c7982d46b4c6023309ee60aa6403590d716f81d6891a7e91ed2856fb"
GRAFANA = "4175ab0ad2889dabb6ca73c5167a41544c7eac86c8f237be26aa090360e9bebf"


def check(binary: Path, expected: str):
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError(
            "Missing executable. See the Apple Silicon prerequisites in docs/STACK.md."
        )
    with binary.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(
                "Executable does not match the qualified build. Check the vendor checksum and version."
            )


@contextmanager
def dashboard(home: Path, root: Path, m: Monitor):
    port = free_port()
    provision(root, m.port)
    secret = secrets.token_urlsafe(32)
    password = root / "dashboard-login"
    write_private(password, secret.encode())
    cfg = root / "demo.ini"
    write_private(cfg, settings(port, secret, secrets.token_hex(32)).encode())
    env = {
        "HOME": str(root),
        "PATH": "/usr/bin:/bin",
        "GOMAXPROCS": "1",
        "GOMEMLIMIT": "300MiB",
    }
    for name in ("data", "plugins", "logs", "provisioning"):
        env["GF_PATHS_" + name.upper()] = str(root / name)
    with (root / "grafana.log").open("wb") as log:
        proc = subprocess.Popen(
            [
                str(home / "bin/grafana"),
                "server",
                "--homepath",
                str(home),
                "--config",
                str(cfg),
            ],
            cwd=home,
            env=env,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(160):
                if proc.poll() is not None:
                    raise RuntimeError("Grafana exited before accepting connections.")
                conn = HTTPConnection(HOST, port, timeout=1)
                try:
                    conn.request("GET", "/api/health")
                    if conn.getresponse().status == 200:
                        break
                except OSError:
                    pass
                finally:
                    conn.close()
                time.sleep(0.25)
            else:
                raise TimeoutError("Grafana startup timed out.")
            m.config = replace(
                m.config,
                grafana=f"http://{HOST}:{port}/d/checkout-lab/checkout-evidence",
            )
            print(
                f"Optional Grafana login · admin · temporary password file {password}",
                flush=True,
            )
            yield
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prometheus",
        type=Path,
        required=True,
        help="Path to the verified Prometheus executable",
    )
    parser.add_argument(
        "--grafana-home", type=Path, help="Optional verified Grafana OSS directory"
    )
    args = parser.parse_args()
    if sys.platform != "darwin" or os.geteuid() == 0:
        parser.error("Use an unprivileged Apple Silicon Mac account.")
    os.umask(0o077)
    check(args.prometheus, PROM)
    if args.grafana_home:
        check(args.grafana_home / "bin/grafana", GRAFANA)
    with ExitStack() as stack:
        root = Path(stack.enter_context(TemporaryDirectory())).resolve()
        if shutil.disk_usage(root).free < 10 * 1024**3:
            raise RuntimeError("Leave 10 GiB of free storage for the demo.")
        done, stop = Event(), Event()
        thread = Thread(target=resources, args=(done, stop, root, []))
        thread.start()
        stack.callback(thread.join)
        stack.callback(done.set)
        print(
            "Starting owned loopback services. Waiting for a fresh Prometheus scrape.",
            flush=True,
        )
        m = stack.enter_context(Monitor(args.prometheus, root / "monitor").running())
        if args.grafana_home:
            stack.enter_context(
                dashboard(args.grafana_home.resolve(), root / "dashboard", m)
            )
        a = Archive.create(ROOT)
        collect(m, a, stop, ["release", "shared", "missing"], "unscored-walkthrough/v1")
        packets = restore(a)
        with Viewer(a.directory) as viewer:
            viewer.update("recorded", packets)
            print(f"Private run {a.id}")
            print(f"Open http://{HOST}:{viewer.port}/")
            print(f"Read the temporary local code from {viewer.code_path}", flush=True)
            print(
                "Recorded controlled traffic. Choose 1.1 to begin. Ctrl-C closes the lab and dashboard. Maximum 15 minutes.",
                flush=True,
            )
            while time.monotonic() < viewer.expires:
                if stop.wait(0.5):
                    raise RuntimeError(
                        "Resource stop. Check free memory, swap and disk."
                    )
                if not m.server or m.server.poll() is not None:
                    raise RuntimeError(
                        "Prometheus stopped. The signed replay remains available."
                    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Local services stopped.")
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except (RuntimeError, OSError, subprocess.SubprocessError):
        raise SystemExit(
            "Stopped safely. Check disk, available memory, private file permissions and vendor versions in docs/STACK.md."
        ) from None
