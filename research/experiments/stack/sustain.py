"""One half-hour serial qualification. No external load or permanent services."""

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path
from threading import Event, Thread
from uuid import UUID

from aegis.live.archive import Archive, write_private
from aegis.live.ledger import signed
from aegis.live.session import Session, restore, source_id
from aegis.live.sources import Config, fetch
from aegis.live.workload import Workload
from research.experiments.controlled.run import swap
from research.experiments.integration.trial import disk, tree
from research.experiments.stack.monitor import HOST, MAP, Monitor, gauges


def percentile(values, probability):
    return sorted(values)[math.ceil(probability * len(values)) - 1]


def metric(pattern: str, text: str) -> str:
    match = re.search(pattern, text)
    if not match:
        raise ValueError("unrecognized host metric")
    return match[1]


def resources(done: Event, stop: Event, path: Path, samples: list):
    totals = {}
    started = time.monotonic()
    bad = 0
    try:
        while not done.is_set():
            ps = subprocess.check_output(
                ["/bin/ps", "-axo", "pid=,ppid=,rss=,time="], text=True, timeout=3
            )
            rss, count = tree(ps, os.getpid(), totals)
            pressure = subprocess.check_output(
                ["/usr/bin/memory_pressure", "-Q"], text=True, timeout=3
            )
            free = int(pressure.split()[-1].strip("%"))
            used = float(metric(r"used\s*=\s*([.0-9]+)M", swap()))
            vm = subprocess.check_output(["/usr/bin/vm_stat"], text=True, timeout=3)
            pages = int(vm.split("page size of ")[1].split()[0])
            available = sum(
                int(metric("Pages " + name + r":\s+(\d+)", vm))
                for name in ("free", "speculative")
            )
            elapsed = time.monotonic() - started
            size = disk(path)
            space = shutil.disk_usage(path).free
            samples.append(
                {
                    "elapsed": elapsed,
                    "rss": rss,
                    "processes": count,
                    "cpu": sum(totals.values()),
                    "pressure_free_pct": free,
                    "swap_mib": used,
                    "free_and_speculative_bytes": available * pages,
                    "bytes": size,
                    "free_disk": space,
                }
            )
            bad = bad + 1 if free < 10 or used - samples[0]["swap_mib"] > 768 else 0
            if (
                bad >= 2
                or elapsed > 2100
                or size >= 1024**3
                or rss >= 2 * 1024**3
                or space < 10 * 1024**3
            ):
                stop.set()
                return
            done.wait(2)
    except Exception:
        stop.set()
        raise


def reader(root: Path, port: int, start: int, end: int, previous: str):
    config = Config(f"http://{HOST}:{port}", MAP, step_s=1, fresh_s=10)
    scope = source_id(config)
    if previous:
        restore(Archive.open(root, UUID(previous)), scope)
    inputs = fetch(config, start, end)
    archive = Archive.create(root)
    session = Session(archive, scope)
    session.append(inputs, start, end, time.time_ns(), 1, 1)
    session.seal()
    print(
        json.dumps(
            {
                "owner": str(archive.id),
                "rows": inputs["prometheus"]["rows"],
                "status": inputs["prometheus"]["status"],
            }
        )
    )


def wait_up(m: Monitor):
    # After WAL replay the last successful up can predate this process.
    barrier = time.time()
    query = 'timestamp(up{job="shop"}) and (up{job="shop"} == 1)'
    for _ in range(60):
        result = m.read(query)["data"]["result"]
        if len(result) == 1 and barrier < float(result[0]["value"][1]) <= time.time():
            return
        time.sleep(0.25)
    raise TimeoutError("no scrape target")


def exercise(m: Monitor, root: Path, stop: Event, log: dict):
    wait_up(m)
    t0 = time.monotonic()
    log["start_epoch"] = time.time()
    previous = ""
    total = 0

    def pace(target):
        if stop.wait(max(0, t0 + target - time.monotonic())):
            raise RuntimeError("resource stop")

    for n in range(60):
        pace(30 * n)
        start = int(time.time())
        expected = set()
        with Workload() as app:
            for b in range(4):
                pace(30 * n + 6 * b)
                if n == 15 and b == 0:
                    total = 0
                rows = []
                for _ in range(8):
                    before = time.monotonic()
                    span = app.request("v1")
                    log["latency_ms"].append((time.monotonic() - before) * 1000)
                    log["errors"] += sum(
                        o.error for o in span if o.service == "gateway"
                    )
                    rows.extend(span)
                    total += 1
                    time.sleep(0.04)
                m.body = gauges(rows, total)
                latest = max(o.event_ns + o.duration_ns for o in rows) / 1e9
                for svc in MAP.values():
                    expected.add(
                        (
                            svc,
                            max(
                                o.event_ns + o.duration_ns
                                for o in rows
                                if o.service == svc
                            )
                            / 1e9,
                        )
                    )
                for _ in range(20):
                    vector = m.read("max(aegis_observed_seconds)")["data"]["result"]
                    if vector and abs(float(vector[0]["value"][1]) - latest) < 0.000001:
                        log["lag_ms"].append((time.time() - latest) * 1000)
                        break
                    time.sleep(0.15)
            if app.totals() != {s: 32 for s in MAP.values()}:
                raise RuntimeError("SDK count")
        pace(30 * n + 21)
        end = int(time.time())
        begin = time.monotonic()
        child = subprocess.run(
            [
                sys.executable,
                "-m",
                "research.experiments.stack.sustain",
                "read",
                str(root),
                str(m.port),
                str(start),
                str(end),
                previous,
            ],
            text=True,
            capture_output=True,
            check=True,
            timeout=8,
        )
        result = json.loads(child.stdout)
        previous = result["owner"]
        rows = result["rows"]
        identities = {(r["service"], r["observed_s"]) for r in rows}
        log["windows"].append(
            {
                "start": start,
                "end": end,
                "receipt": previous,
                "state": result["status"],
                "reader_ms": (time.monotonic() - begin) * 1000,
                "samples": len(rows),
                "missing": len(expected - identities),
                "extra": len(identities - expected),
                "duplicates": len(rows) - len(identities),
                "requests": sum(r["requests"] for r in rows),
            }
        )
        if n == 15:
            log["resets"] = m.read("resets(orders_total[60s])")["data"]["result"][0][
                "value"
            ][1]
        if n == 29:
            begin = time.monotonic()
            m.stop()
            log["outage"] = fetch(m.config, start, end)["prometheus"]["status"]
            m.start()
            wait_up(m)
            recovered = fetch(m.config, start, end)["prometheus"]
            log["restart"] = {
                "seconds": time.monotonic() - begin,
                "identical": recovered["rows"] == rows,
                "state": recovered["status"],
            }
        print(
            n + 1,
            result["status"],
            len(rows),
            round(time.monotonic() - t0, 2),
            flush=True,
        )
    pace(1800)
    log["duration"] = time.monotonic() - t0
    log["last_replay"] = len(
        restore(Archive.open(root, UUID(previous)), source_id(m.config))
    )


def run(binary: Path, scratch: Path, root: Path):
    if os.geteuid() == 0 or sys.platform != "darwin":
        raise SystemExit("Use an unprivileged macOS account.")
    os.umask(0o077)
    study = Archive.create(root)
    log = {"latency_ms": [], "errors": 0, "lag_ms": [], "windows": [], "resources": []}
    done, stop = Event(), Event()
    scratch.mkdir(mode=0o700)
    thread = Thread(target=resources, args=(done, stop, scratch, log["resources"]))
    thread.start()
    try:
        with Monitor(binary, scratch / "monitor").running() as monitor:
            exercise(monitor, root, stop, log)
        if stop.is_set():
            raise RuntimeError("resource stop")
    except BaseException as exc:
        study.write(
            "failure", {"reason": type(exc).__name__, "completed": len(log["windows"])}
        )
        raise
    finally:
        done.set()
        thread.join()
        samples = log.pop("resources")
        log["chunks"] = []
        for index in range(0, len(samples), 200):
            data = signed(
                study.id,
                study.key,
                {"index": index, "samples": samples[index : index + 200]},
            )
            write_private(study.directory / f"samples-{index}", data)
            log["chunks"].append(sha256(data).hexdigest())
        study.write("scores", log)
        if study.read("scores") != log:
            raise ValueError("score verification failed")
        print("Archive", study.id, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "read":
        reader(
            Path(sys.argv[2]),
            int(sys.argv[3]),
            int(sys.argv[4]),
            int(sys.argv[5]),
            sys.argv[6],
        )
    else:
        run(*map(Path, sys.argv[1:]))
