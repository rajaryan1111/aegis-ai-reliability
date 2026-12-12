"""Local owner review and observation of the fixed, enrolled guest recovery flag."""

import argparse
import fcntl
import json
import os
import re
import stat
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import UUID, uuid4

from research.experiments.p4 import live_outbox
from research.experiments.p4.live_admission import (
    SCOPE,
    admitted,
    create_file,
    digest,
    enroll,
    private_read,
)
from research.experiments.p4.target_store import NAMESPACE, canonical

SECOND = 10**9
MINUTE = 60 * SECOND
ZERO = "0" * 64


def check_window_evidence(directory, summary):
    name = summary.get("sha256")
    if not isinstance(name, str) or not re.fullmatch("[a-f0-9]{64}", name):
        raise ValueError("invalid observation digest")
    raw = private_read(directory / "evidence" / (name + ".json"))
    if digest(raw) != name:
        raise ValueError("observation evidence changed")
    window = json.loads(raw)
    if canonical({k: v for k, v in window.items() if k != "samples"}) != canonical(
        {k: v for k, v in summary.items() if k != "sha256"}
    ):
        raise ValueError("observation summary changed")


class Journal:
    """The CLI holds one absolute per-guest lock through each decision."""

    def __init__(self, directory, scope):
        self.path = directory / "audit.jsonl"
        self.scope = {k: scope[k] for k in SCOPE}
        self.rows = []
        self.control = (
            live_outbox.Control(directory, self.scope)
            if (directory / live_outbox.CONFIG).exists()
            else None
        )
        saved = private_read(self.path) if self.path.exists() else b""
        lines = self.control.rows() if self.control else saved.splitlines(keepends=True)
        raw = b"".join(lines)
        if not raw.startswith(saved) or (saved and not saved.endswith(b"\n")):
            raise ValueError("audit integrity failure: projection diverged")
        previous = ZERO
        for seq, line in enumerate(lines, 1):
            row = json.loads(line)
            body = {k: v for k, v in row.items() if k != "hash"}
            if (
                line != canonical(row) + b"\n"
                or row["seq"] != seq
                or row["previous"] != previous
                or any(row[k] != v for k, v in self.scope.items())
                or digest(canonical(body)) != row["hash"]
            ):
                raise ValueError("audit integrity failure")
            for window in row["data"].get("windows", []):
                check_window_evidence(directory, window)
            if "window" in row["data"]:
                check_window_evidence(directory, row["data"]["window"])
            previous = row["hash"]
            self.rows.append(row)
        if raw != saved:
            # Recover only a verified prefix from committed DB rows. Never send.
            live_outbox.project(self.path, raw)

    def append(self, entries, packet=None):
        previous = self.rows[-1]["hash"] if self.rows else ZERO
        rows = []
        for seq, (event, data) in enumerate(entries, len(self.rows) + 1):
            body = dict(
                **self.scope,
                seq=seq,
                previous=previous,
                at_ns=time.time_ns(),
                event=event,
                data=data,
            )
            previous = digest(canonical(body))
            rows.append(dict(**body, hash=previous))
        if self.control:
            self.control.append(rows, packet)
            live_outbox.project(
                self.path, b"".join(canonical(r) + b"\n" for r in (*self.rows, *rows))
            )
        else:
            if packet or any(
                r["event"] in {"APPROVED", "DISPATCH_INTENT"} for r in rows
            ):
                raise PermissionError("transactional policy registration required")
            # Historical trials keep their original evidence format for reconciliation.
            with self.path.open("ab") as out:
                os.fchmod(out.fileno(), 0o600)
                for row in rows:
                    out.write(canonical(row) + b"\n")
                out.flush()
                os.fsync(out.fileno())
        self.rows.extend(rows)

    def add(self, event, **data):
        self.append([(event, data)])

    def events(self, event):
        return [r["data"] for r in self.rows if r["event"] == event]

    def proposal(self, proposal):
        for data in self.events("PROPOSED"):
            if data["grant"]["proposal"] == proposal:
                return data
        raise ValueError("unknown proposal")

    def evidence(self, window):
        raw = canonical(window)
        name = digest(raw)
        directory = self.path.parent / "evidence"
        directory.mkdir(mode=0o700, exist_ok=True)
        path = directory / (name + ".json")
        if not path.exists():
            create_file(path, raw)
        elif digest(private_read(path)) != name:
            raise ValueError("evidence collision")
        return {**{k: v for k, v in window.items() if k != "samples"}, "sha256": name}


def verify_observer_history(guest, journal):
    """Recheck historical native evidence against the enrolled boot's public key."""
    from research.experiments.p4 import observer_attestation as observer

    public = guest.config["observer_public_key"]
    seen = set()
    for row in journal.rows:
        data = row["data"]
        windows = [*data.get("windows", [])]
        if "window" in data:
            windows.append(data["window"])
        for window in windows:
            sha = window["sha256"]
            if sha in seen:
                continue
            raw = private_read(guest.directory / "evidence" / (sha + ".json"))
            full = json.loads(raw)
            if (
                digest(raw) != sha
                or observer.digest(full["samples"]) != full["samples_sha256"]
            ):
                raise ValueError("observer samples changed")
            observer.verify(
                public,
                observer.WINDOW,
                observer.window_body(full),
                full["observer_signature"],
            )
            seen.add(sha)
        if row["event"] in ("RESOLVED", "MANUAL"):
            approval = journal.proposal(data["proposal"])["grant"]
            receipts = [
                r["receipt"]
                for r in journal.events("RECEIPT")
                if r["receipt"]["proposal"] == data["proposal"]
            ]
            if len(receipts) != 1:
                raise ValueError("observer verdict lacks unique receipt")
            expected = {
                "proposal": data["proposal"],
                "grant_sha256": digest(canonical(approval)),
                "receipt_sha256": digest(canonical(receipts[0])),
                "event": row["event"],
                "reason": data["reason"],
                "windows": [w["sha256"] for w in windows],
            }
            proof = data["observer_proof"]
            if canonical(expected) != canonical(proof["data"]):
                raise ValueError("observer verdict binding changed")
            observer.verify(public, observer.VERDICT, expected, proof["signature"])


def state_matches(guest, grant, *, after=False):
    state = guest.observe()
    if (
        not state
        or any(state[k] != grant[k] for k in SCOPE)
        or type(state["generation"]) is not int
        or state["generation"] != grant["generation"] + int(after)
        or type(state["fault"]) is not int
        or state["fault"] != int(grant["desired" if after else "current"])
    ):
        raise ValueError("guest state changed")


def measured(guest, journal, count, generation, *, boot=None):
    rows = []
    for window in guest.start_windows(count):
        if (
            any(window[k] != journal.scope[k] for k in SCOPE)
            or window["generation"] != generation
            or str(UUID(window["boot"])) != window["boot"]
            or (boot and window["boot"] != boot)
            or window["end_ns"] - window["start_ns"] != MINUTE
            or (rows and window["start_ns"] != rows[-1]["end_ns"])
            or not -SECOND <= time.time_ns() - window["end_ns"] <= 5 * SECOND
            or len(window["samples"]) != window["requests"]
            or window["requests"] != 60
            or not 0 <= window["errors"] <= window["requests"]
            or not 0 <= window["guard"] <= window["requests"]
            or window["p95_ms"] <= 0
        ):
            raise ValueError("incomplete or stale independent observation")
        boot = window["boot"]
        summary = journal.evidence(window)
        rows.append(summary)
        yield summary
    if len(rows) != count:
        raise ValueError("missing observer window")


def degraded(window, baseline_ms):
    return (
        window["errors"] * 100 > window["requests"]
        or window["p95_ms"] * 5 > baseline_ms * 6
    )


def post_healthy(window, proposal):
    return (
        not degraded(window, proposal["baseline_ms"])
        and window["guard"] <= proposal["guard_max"]
    )


def verify_receipt(guest, journal, grant):
    receipt = guest.observe(grant["proposal"])
    expected = {k: grant[k] for k in (*SCOPE, "proposal", "operation", "parent")}
    expected.update(
        digest=digest(canonical(grant)),
        prior=grant["current"],
        applied=grant["desired"],
        generation=grant["generation"] + 1,
    )
    if not receipt or type(receipt.get("applied_at")) is not int:
        raise ValueError("durable receipt unavailable; dispatch outcome uncertain")
    expected["applied_at"] = receipt["applied_at"]
    if (
        canonical(expected) != canonical(receipt)
        or not grant["approved_at"] <= receipt["applied_at"] < grant["expires_epoch"]
    ):
        raise ValueError("durable receipt conflicts with signed grant")
    state_matches(guest, grant, after=True)
    seen = [
        d["receipt"]
        for d in journal.events("RECEIPT")
        if d["receipt"]["proposal"] == grant["proposal"]
    ]
    if seen and seen != [receipt]:
        raise ValueError("receipt conflict with journal")
    if not seen:
        journal.add("RECEIPT", receipt=receipt)
    return receipt


def propose(guest, journal, parent=None):
    # After an intent, only reconciliation may resolve lost acknowledgements.
    receipts = {d["receipt"]["proposal"] for d in journal.events("RECEIPT")}
    if any(d["proposal"] not in receipts for d in journal.events("DISPATCH_INTENT")):
        raise ValueError("pending dispatch requires reconciliation")
    if journal.control is None:
        raise PermissionError(
            "transactional policy registration required for new proposal"
        )
    state = guest.observe()
    if not state or any(state[k] != journal.scope[k] for k in SCOPE):
        raise ValueError("guest scope mismatch")
    generation = state["generation"]
    if parent:
        old = journal.proposal(parent)
        if (
            old["grant"]["parent"] is not None
            or parent not in receipts
            or not any(
                d["proposal"] == parent and d["reason"] == "unresolved_at_deadline"
                for d in journal.events("MANUAL")
            )
        ):
            raise ValueError("independently unresolved original recovery required")
        receipt = verify_receipt(guest, journal, old["grant"])
        basis = [*measured(guest, journal, 1, generation, boot=old["boot"])]
        if post_healthy(basis[-1], old):
            raise ValueError("rollback candidate cleared")
        evidence = receipt["digest"]
        prior_receipt_hash = digest(canonical(receipt))
        baseline, guard = old["baseline_ms"], old["guard_max"]
    else:
        if state["fault"] != 1 or receipts:
            raise ValueError("fresh faulted guest required")
        previous = journal.events("BASELINE")
        if previous:
            saved = previous[-1]
            if saved["generation"] != generation:
                raise ValueError("baseline generation changed")
            basis = [
                *saved["windows"][:5],
                *measured(
                    guest, journal, 1, generation, boot=saved["windows"][0]["boot"]
                ),
            ]
        else:
            basis = list(measured(guest, journal, 6, generation))
        baseline = max(w["p95_ms"] for w in basis[:5])
        guard = max(w["guard"] for w in basis[:5])
        if any(w["errors"] * 100 > w["requests"] for w in basis[:5]) or not degraded(
            basis[-1], baseline
        ):
            raise ValueError("healthy baseline and degraded evidence required")
        if not previous:
            journal.add("BASELINE", generation=generation, windows=basis)
        evidence = digest(
            canonical(
                {
                    "baseline": (previous[-1]["windows"] if previous else basis),
                    "latest": basis[-1],
                }
            )
        )
        prior_receipt_hash = None
    now = int(time.time())
    grant = dict(
        **journal.scope,
        version=1,
        mode="guest_fixture",
        audience="guest_fixture_runner",
        decision="APPROVED",
        revision=1,
        policy=1,
        proposal=str(uuid4()),
        nonce=str(uuid4()),
        operation="restore_demo_flag" if parent else "set_demo_fault",
        current=not bool(parent),
        desired=bool(parent),
        generation=generation,
        evidence=evidence,
        parent=parent,
        parent_receipt_sha256=prior_receipt_hash,
        approved_at=now,
        expires_epoch=now + 300,
    )
    state_matches(guest, grant)
    data = {
        "grant": grant,
        "baseline_ms": baseline,
        "guard_max": guard,
        "boot": basis[-1]["boot"],
        "windows": basis,
    }
    journal.add("PROPOSED", **data)
    return data


def show(data):
    grant = data["grant"]
    latest = data["windows"][-1]
    print(
        "Review only. No signature has been collected for this proposal.",
        "Compensation restores the earlier flag and may reintroduce failures."
        if grant["parent"]
        else "Clearing this fixture flag may leave a separate fault unresolved.",
        f"Observed checkout failures {latest['errors']}/{latest['requests']}, "
        f"p95 {latest['p95_ms']} ms, guard errors {latest['guard']}.",
        "Verify scope, generation, expiry and digest. Decline on any mismatch.",
        "A receipt confirms execution only. Require three healthy observer windows.",
        sep="\n",
        flush=True,
    )
    print(json.dumps(grant, indent=2, sort_keys=True), flush=True)
    print("Unsigned proposal SHA-256", digest(canonical(grant)), flush=True)
    print(
        "Observed baseline p95 (ms)",
        data["baseline_ms"],
        "downstream error limit",
        data["guard_max"],
        flush=True,
    )


def owner_signature(key: Path, signer: str, raw: bytes) -> bytes:
    # Invoked in the owner's terminal only. Require the encrypted key for every decision.
    if not os.isatty(0) or not os.isatty(1):
        raise PermissionError("interactive owner terminal required")
    info = key.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise PermissionError("owner-private signing key required")
    if " ".join(Path(str(key) + ".pub").read_text().split()[:2]) != signer:
        raise PermissionError("key does not match this guest enrollment")
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("SSH_AUTH_SOCK", "SSH_ASKPASS", "DISPLAY")
    }
    env["SSH_ASKPASS_REQUIRE"] = "never"
    kg = "/usr/bin/ssh-keygen"
    if (
        subprocess.run(
            [kg, "-y", "-P", "", "-f", str(key)],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        ).returncode
        == 0
    ):
        raise PermissionError("passphrase-protected owner key required")
    confirmed = input(
        "To authorize this exact guest action, type APPROVE followed by its SHA-256: "
    )
    if confirmed != "APPROVE " + digest(raw):
        raise PermissionError("owner declined")
    result = subprocess.run(
        [kg, "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
        env=env,
        input=raw,
        stdout=subprocess.PIPE,
        check=True,
        timeout=90,
    )
    return result.stdout


def verify_signature(raw, signature, signer, directory):
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        allowed, sig = Path(temp) / "signers", Path(temp) / "signature"
        create_file(allowed, ("aegis-approver " + signer + "\n").encode())
        create_file(sig, signature)
        subprocess.run(
            [
                "/usr/bin/ssh-keygen",
                "-Y",
                "verify",
                "-f",
                str(allowed),
                "-I",
                "aegis-approver",
                "-n",
                NAMESPACE,
                "-s",
                str(sig),
            ],
            input=raw,
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=3,
        )


def approve(guest, journal, data, key):
    grant = data["grant"]
    proposal = grant["proposal"]
    if journal.control is None:
        raise PermissionError("transactional policy registration required for approval")
    if journal.events("PROPOSED")[-1] != data or any(
        d["proposal"] == proposal
        for name in ("DISPATCH_INTENT", "APPROVED", "DECLINED")
        for d in journal.events(name)
    ):
        raise ValueError("superseded or previously reviewed action")
    state_matches(guest, grant)
    (latest,) = measured(guest, journal, 1, grant["generation"], boot=data["boot"])
    if grant["parent"] and post_healthy(latest, data):
        raise ValueError("rollback candidate cleared")
    if not grant["parent"] and not degraded(latest, data["baseline_ms"]):
        raise ValueError("recovery candidate cleared")
    if not grant["approved_at"] <= time.time() < grant["expires_epoch"]:
        raise PermissionError("proposal expired; request a new proposal")
    show(data)
    raw = canonical(grant)
    signer = admitted(guest)["signer"]
    try:
        signature = owner_signature(key, signer, raw)
    except PermissionError as error:
        if str(error) == "owner declined":
            journal.add("DECLINED", proposal=proposal)
        raise
    verify_signature(raw, signature, signer, guest.directory)
    if Journal(guest.directory, journal.scope).rows != journal.rows:
        raise ValueError("audit changed during review")
    if (
        not grant["approved_at"] <= time.time() < grant["expires_epoch"]
        or time.time_ns() - latest["end_ns"] > MINUTE
    ):
        raise PermissionError("review or health evidence expired")
    admitted(guest)
    state_matches(guest, grant)
    # Persist the exact executable packet, single-use nonce and both audit transitions
    # together. A crash after this point requires reconciliation; never redeliver it here.
    grant_hash = digest(raw)
    journal.append(
        [
            (
                "APPROVED",
                {
                    "proposal": proposal,
                    "digest": grant_hash,
                    "signature_sha256": digest(signature),
                    "window": latest,
                },
            ),
            ("DISPATCH_INTENT", {"proposal": proposal, "digest": grant_hash}),
        ],
        packet=(raw, signature),
    )
    packet = journal.control.packet(proposal)
    if packet != (raw, signature):
        raise ValueError("durable dispatch differs from reviewed grant")
    try:
        guest.dispatch(*packet)
    except (OSError, ValueError, subprocess.SubprocessError):
        # Only a matching independent durable receipt can resolve a failed transport.
        return verify_receipt(guest, journal, grant)
    return verify_receipt(guest, journal, grant)


def observe_outcome(guest, journal, data):
    grant = data["grant"]
    proposal = grant["proposal"]
    if not any(d["proposal"] == proposal for d in journal.events("DISPATCH_INTENT")):
        raise PermissionError("no prior approved dispatch")
    receipt = verify_receipt(guest, journal, grant)
    for event in ("RESOLVED", "MANUAL"):
        if any(d["proposal"] == proposal for d in journal.events(event)):
            return event
    # applied_at has second resolution. Admit only entire minutes after the receipt.
    deadline = (receipt["applied_at"] + 300) * SECOND
    recent = []
    for saved in journal.events("HEALTH_WINDOW"):
        if saved["proposal"] == proposal:
            recent.append(saved["window"])
    remaining = max(0, min(5, int((deadline - time.time_ns()) // MINUTE)))
    for window in (
        measured(guest, journal, remaining, receipt["generation"], boot=data["boot"])
        if remaining
        else ()
    ):
        if (
            window["start_ns"] < receipt["applied_at"] * SECOND
            or window["end_ns"] > deadline
        ):
            raise ValueError("post-action observation outside deadline")
        if recent and window["start_ns"] != recent[-1]["end_ns"]:
            recent = []
        journal.add("HEALTH_WINDOW", proposal=proposal, window=window)
        recent.append(window)
        state_matches(guest, grant, after=True)
        if len(recent) >= 3 and all(post_healthy(w, data) for w in recent[-3:]):
            journal.add(
                "RESOLVED",
                proposal=proposal,
                reason="three_healthy_minutes",
                windows=recent[-3:],
                observer_proof=guest.verdict(
                    data, recent[-3:], "RESOLVED", "three_healthy_minutes"
                ),
            )
            return "RESOLVED"
    while time.time_ns() < deadline:
        time.sleep(max(0, min(3, (deadline - time.time_ns()) / SECOND)))
    state_matches(guest, grant, after=True)
    # Positive failure evidence must be fresh at the deadline before compensation.
    failed = bool(
        recent
        and 0 <= deadline - recent[-1]["end_ns"] <= MINUTE
        and not post_healthy(recent[-1], data)
    )
    reason = "unresolved_at_deadline" if failed else "inconclusive_evidence"
    journal.add(
        "MANUAL",
        proposal=proposal,
        reason=reason,
        windows=recent,
        observer_proof=guest.verdict(data, recent, "MANUAL", reason),
    )
    return "MANUAL"


def main():
    from research.experiments.p4.guest_transport import Guest

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="private directory for exactly one guest"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("enroll").add_argument("qualification_directory", type=Path)
    commands.add_parser("provision-control").add_argument("lab", type=Path)
    commands.add_parser("propose").add_argument("--parent", type=UUID)
    review = commands.add_parser("review")
    review.add_argument("proposal", type=UUID)
    review.add_argument("--key", required=True, type=Path)
    commands.add_parser("observe").add_argument("proposal", type=UUID)
    # Show and separately confirm the exact grant in the local owner's terminal.
    current = commands.add_parser("review-current")
    current.add_argument("--key", required=True, type=Path)
    current.add_argument("--parent", type=UUID)
    args = parser.parse_args()
    os.umask(0o077)
    guest = Guest(args.directory)
    with (guest.directory / "review.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.command == "enroll":
            print(json.dumps(enroll(guest, args.qualification_directory), indent=2))
            return
        registration = admitted(guest)
        if args.command == "provision-control":
            from aegis.lab import connections

            live_outbox.provision(
                guest.directory, registration, connections(args.lab)["admin"]
            )
            print("Scoped control queue provisioned")
            return
        journal = Journal(guest.directory, registration)
        if journal.control:
            verify_observer_history(guest, journal)
        if args.command == "review-current":
            if not os.isatty(0) or not os.isatty(1):
                raise PermissionError("interactive owner terminal required")
            records = journal.events("PROPOSED")
            parent = str(args.parent) if args.parent else None
            latest = records[-1] if records else None
            if (
                latest
                and any(
                    row["proposal"] == latest["grant"]["proposal"]
                    for name in ("APPROVED", "DISPATCH_INTENT", "DECLINED")
                    for row in journal.events(name)
                )
                and latest["grant"]["parent"] == parent
            ):
                raise ValueError(
                    "already reviewed; inspect the recorded decision or receipt"
                )
            if (
                latest is None
                or latest["grant"]["parent"] != parent
                or latest["grant"]["expires_epoch"] - time.time() < 100
            ):
                print("Measuring the fixture for a fresh proposal.", flush=True)
                latest = propose(guest, journal, parent)
            show(latest)
            approve(guest, journal, latest, args.key)
            print(observe_outcome(guest, journal, latest))
        elif args.command == "propose":
            show(propose(guest, journal, str(args.parent) if args.parent else None))
        else:
            data = journal.proposal(str(args.proposal))
            if args.command == "review":
                approve(guest, journal, data, args.key)
            print(observe_outcome(guest, journal, data))


if __name__ == "__main__":
    main()
