"""Measure paired guest checkout and downstream GETs at 1 Hz, emitting complete minutes."""

import argparse
import http.client
import json
import time
from contextlib import closing
from uuid import UUID

SECOND = 10**9
PORT = 8765
SCOPE = ("tenant", "target", "incident", "boot")


def fetch(path: str, port=PORT) -> dict:
    if path not in ("/checkout", "/guard"):
        raise ValueError("unsupported probe path")
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=0.4)) as conn:
        sent = time.time_ns()
        before = time.monotonic_ns()
        conn.request("GET", path)
        with conn.getresponse() as reply:
            raw = reply.read(1025)
            latency = time.monotonic_ns() - before
            received = time.time_ns()
            if (
                reply.status not in (200, 503)
                or len(raw) > 1024
                or reply.getheader("Content-Type") != "application/json"
            ):
                raise ValueError("missing source evidence")
            payload = json.loads(raw)
            if (
                not isinstance(payload, dict)
                or set(payload) != {*SCOPE, "generation", "source_ns", "path"}
                or payload["path"] != path
            ):
                raise ValueError("invalid source evidence")
            return dict(
                payload,
                status=reply.status,
                sent_ns=sent,
                received_ns=received,
                latency_ns=latency,
            )


def windows(
    count: int,
    *,
    read=fetch,
    monotonic=time.monotonic_ns,
    wall=time.time_ns,
    sleep=time.sleep,
):
    if type(count) is not int or not 1 <= count <= 30:
        raise ValueError("use 1 to 30 windows")
    start = monotonic()
    epoch = wall()

    def wait_for_slot(offset):
        due = start + offset
        sleep(max(0, due - monotonic()) / SECOND)
        utc_wait = epoch + offset - wall()
        if utc_wait > SECOND // 10:
            raise ValueError("observer cadence or clock discontinuity")
        if utc_wait > 0:
            sleep(utc_wait / SECOND)

    scope = None
    for minute in range(count):
        pairs = []
        generation = None
        for second in range(60):
            slot = (minute * 60 + second) * SECOND
            due = start + slot
            wait_for_slot(slot)
            if (
                not 0 <= monotonic() - due < SECOND // 4
                or abs(wall() - epoch - (monotonic() - start)) > SECOND // 10
            ):
                raise ValueError("observer cadence or clock discontinuity")
            pair = {}
            for path in ("/checkout", "/guard"):
                row = read(path)
                ids = tuple(row[key] for key in SCOPE)
                if any(str(UUID(value)) != value for value in ids):
                    raise ValueError("invalid source identity")
                if scope is None:
                    scope = ids
                if generation is None:
                    generation = row["generation"]
                if (
                    scope != ids
                    or type(row["generation"]) is not int
                    or row["generation"] <= 0
                    or row["generation"] != generation
                    or row["path"] != path
                    or row["status"] not in (200, 503)
                ):
                    raise ValueError("mixed observation scope or generation")
                if (
                    not all(
                        type(row[k]) is int
                        for k in ("sent_ns", "source_ns", "received_ns", "latency_ns")
                    )
                    or not epoch + slot - 1_000_000
                    <= row["sent_ns"]
                    <= row["source_ns"]
                    <= row["received_ns"]
                    < epoch + slot + SECOND
                    or not 0 < row["latency_ns"] < SECOND
                    or abs(row["received_ns"] - row["sent_ns"] - row["latency_ns"])
                    > SECOND // 10
                ):
                    raise ValueError("missing or stale source timestamps")
                pair[path[1:]] = row
            if pair["guard"]["sent_ns"] < pair["checkout"]["received_ns"]:
                raise ValueError("out-of-order measurements")
            pairs.append(pair)
        end = (minute + 1) * 60 * SECOND
        wait_for_slot(end)
        if (
            not 0 <= monotonic() - start - end < SECOND // 4
            or abs(wall() - epoch - end) >= SECOND // 4
        ):
            raise ValueError("stale minute boundary")
        checkout = [p["checkout"] for p in pairs]
        yield {
            **{key: checkout[0][key] for key in SCOPE},
            "generation": generation,
            "start_ns": epoch + end - 60 * SECOND,
            "end_ns": epoch + end,
            "requests": len(checkout),
            "errors": sum(r["status"] != 200 for r in checkout),
            "p95_ms": (sorted(r["latency_ns"] for r in checkout)[56] + 999999)
            // 1000000,
            "guard": sum(p["guard"]["status"] != 200 for p in pairs),
            "samples": pairs,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--windows", type=int, required=True)
    for window in windows(parser.parse_args().windows):
        print(json.dumps(window, sort_keys=True, separators=(",", ":")), flush=True)
