"""Observer-owned measurements and verdicts for the networkless native fixture."""

import hashlib
import itertools
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

if __package__:
    from . import target_store
else:
    import target_store

DIRECTORY = Path("/tmp/aegis-observer")
WINDOW = "aegis-health-window-v1"
VERDICT = "aegis-health-verdict-v1"
MINUTE = 60_000_000_000
SCOPE = ("tenant", "target", "incident")


def digest(data):
    return hashlib.sha256(target_store.canonical(data)).hexdigest()


def initialize():
    if os.getuid() != 10002:
        raise PermissionError("observer identity required")
    DIRECTORY.mkdir(mode=0o700)
    subprocess.run(
        [
            "/usr/bin/ssh-keygen",
            "-q",
            "-t",
            "ed25519",
            "-N",
            "",
            "-C",
            "observer",
            "-f",
            str(DIRECTORY / "identity"),
        ],
        check=True,
        timeout=5,
    )
    return (DIRECTORY / "identity.pub").read_text().strip()


def sign(namespace, data):
    return subprocess.check_output(
        [
            "/usr/bin/ssh-keygen",
            "-Y",
            "sign",
            "-q",
            "-f",
            str(DIRECTORY / "identity"),
            "-n",
            namespace,
        ],
        input=target_store.canonical(data),
        timeout=3,
    ).decode("ascii")


def verify(public, namespace, data, signature):
    if not isinstance(signature, str) or len(signature) > 2048:
        raise ValueError("invalid observer signature")
    with tempfile.TemporaryDirectory() as temp:
        allowed = Path(temp) / "signers"
        allowed.write_text("observer " + public + "\n")
        sig = Path(temp) / "signature"
        sig.write_text(signature, encoding="ascii")
        subprocess.run(
            [
                "/usr/bin/ssh-keygen",
                "-Y",
                "verify",
                "-f",
                str(allowed),
                "-I",
                "observer",
                "-n",
                namespace,
                "-s",
                str(sig),
            ],
            input=target_store.canonical(data),
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=3,
        )


def window_body(window):
    return {
        k: v for k, v in window.items() if k not in ("samples", "observer_signature")
    }


def record_window(window):
    if os.getuid() != 10002:
        raise PermissionError("observer identity required")
    window["samples_sha256"] = digest(window["samples"])
    window["observer_signature"] = sign(WINDOW, window_body(window))
    summary = {k: v for k, v in window.items() if k != "samples"}
    summary["sha256"] = digest(window)
    with (DIRECTORY / "windows.jsonl").open("ab") as stream:
        stream.write(target_store.canonical(summary) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    return window


def evaluate(grant, receipt, recovery, history, now_ns):
    """Use only the observer's own window history and target-local committed grant."""
    baseline = [w for w in history if w["generation"] == recovery["generation"]]
    if len(baseline) < 6 or any(
        a["end_ns"] != b["start_ns"] for a, b in itertools.pairwise(baseline[:6])
    ):
        raise ValueError("observer baseline incomplete")
    boot = baseline[0]["boot"]
    if any(w["boot"] != boot or any(w[k] != grant[k] for k in SCOPE) for w in history):
        raise ValueError("observer boot or scope changed")
    if any(w["errors"] * 100 > w["requests"] for w in baseline[:5]):
        raise ValueError("observer baseline unhealthy")
    limit = max(w["p95_ms"] for w in baseline[:5])
    guard = max(w["guard"] for w in baseline[:5])
    if not any(
        digest({"baseline": baseline[:6], "latest": w}) == recovery["evidence"]
        and (w["errors"] * 100 > w["requests"] or 5 * w["p95_ms"] > 6 * limit)
        for w in baseline[5:]
    ):
        raise ValueError("observer evidence differs from consent")
    start = receipt["applied_at"] * 10**9
    deadline = start + 5 * MINUTE
    selected = [
        w
        for w in history
        if w["generation"] == receipt["generation"]
        and start <= w["start_ns"] < w["end_ns"] <= min(now_ns, deadline)
    ]
    streak = []
    healthy = False
    for w in selected:
        if streak and streak[-1]["end_ns"] != w["start_ns"]:
            streak = []
        healthy = (
            w["requests"] >= 30
            and w["errors"] * 100 <= w["requests"]
            and 5 * w["p95_ms"] <= 6 * limit
            and w["guard"] <= guard
        )
        streak = [*streak, w] if healthy else []
        if len(streak) == 3:
            return "RESOLVED", "three_healthy_minutes", streak
    if now_ns < deadline:
        raise ValueError("observer verdict pending")
    failed = bool(
        selected and deadline - selected[-1]["end_ns"] <= MINUTE and not healthy
    )
    return (
        "MANUAL",
        "unresolved_at_deadline" if failed else "inconclusive_evidence",
        selected,
    )


def verdict(grant, recovery):
    if os.getuid() != 10002:
        raise PermissionError("observer identity required")
    receipt = target_store.observe(grant["proposal"])
    original = target_store.observe(recovery["proposal"])
    if (
        not receipt
        or not original
        or receipt["digest"] != digest(grant)
        or original["digest"] != digest(recovery)
    ):
        raise ValueError("no matching committed grant")
    if (
        recovery["parent"] is not None
        or (grant["parent"] or grant["proposal"]) != recovery["proposal"]
    ):
        raise ValueError("invalid recovery lineage")
    state = target_store.observe()
    if (
        any(state[k] != grant[k] or grant[k] != recovery[k] for k in SCOPE)
        or state["generation"] != receipt["generation"]
        or bool(state["fault"]) != receipt["applied"]
    ):
        raise ValueError("observer state changed")
    rows = (DIRECTORY / "windows.jsonl").read_bytes().splitlines()
    event, reason, selected = evaluate(
        grant, receipt, recovery, list(map(json.loads, rows)), time.time_ns()
    )
    data = {
        "proposal": grant["proposal"],
        "grant_sha256": digest(grant),
        "receipt_sha256": digest(receipt),
        "event": event,
        "reason": reason,
        "windows": [w["sha256"] for w in selected],
    }
    return {"data": data, "signature": sign(VERDICT, data)}
