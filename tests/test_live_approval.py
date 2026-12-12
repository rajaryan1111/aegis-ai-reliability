"""Unit tests use disposable generated test keys, SQLite and virtual observer time."""

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from research.experiments.p4 import health_probe, target_store
from research.experiments.p4 import live_approval as live
from research.experiments.p4.live_admission import canonical, digest


class Clock:
    ns = 10**15

    def time_ns(self):
        return self.ns

    def time(self):
        return self.ns / live.SECOND

    def sleep(self, seconds):
        self.ns += round(seconds * live.SECOND)


class Fixture:
    def __init__(self, directory, clock):
        self.scope = {k: str(uuid4()) for k in live.SCOPE}
        self.directory = directory
        self.boot = str(uuid4())
        self.clock = clock
        self.persistent = False
        self.reads = 0
        self.dispatches = 0
        self.lose_ack = False

    def observe(self, proposal=None):
        return target_store.observe(proposal) if proposal else target_store.observe()

    def start_windows(self, count):
        state = target_store.observe()

        def read(path):
            start = self.clock.ns
            if path == "/checkout":
                self.reads += 1
            bad = (
                path == "/checkout"
                and self.reads > 300
                and (self.persistent or state["fault"])
            )
            self.clock.sleep(0.075 if bad else 0.025)
            return dict(
                **self.scope,
                boot=self.boot,
                path=path,
                generation=state["generation"],
                status=503 if bad else 200,
                sent_ns=start,
                source_ns=self.clock.ns,
                received_ns=self.clock.ns,
                latency_ns=self.clock.ns - start,
            )

        yield from health_probe.windows(
            count,
            read=read,
            monotonic=self.clock.time_ns,
            wall=self.clock.time_ns,
            sleep=self.clock.sleep,
        )

    def verdict(self, data, windows, verdict, reason):
        return {"fixture": True, "verdict": verdict, "reason": reason}

    def dispatch(self, raw, signature):
        self.dispatches += 1
        receipt = target_store.apply(raw, signature)
        if self.lose_ack:
            raise TimeoutError("lost test ACK")
        return receipt


@pytest.fixture
def rig(tmp_path, monkeypatch, db_roles):
    clock = Clock()
    guest = Fixture(tmp_path, clock)
    monkeypatch.setattr(live, "time", clock)
    monkeypatch.setattr(target_store, "time", clock)
    monkeypatch.setattr(target_store, "DATABASE", tmp_path / "fixture.sqlite3")
    monkeypatch.setattr(target_store, "SIGNERS", tmp_path / "signers")
    target_store.provision(*(UUID(v) for v in guest.scope.values()))
    key = tmp_path / "disposable-test-key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
    )
    public = " ".join(Path(str(key) + ".pub").read_text().split()[:2])
    target_store.SIGNERS.write_text("aegis-approver " + public + "\n")
    monkeypatch.setattr(live, "admitted", lambda _: {"signer": public})

    def test_signature(_key, _signer, raw):
        return subprocess.check_output(
            [
                "ssh-keygen",
                "-Y",
                "sign",
                "-q",
                "-f",
                str(key),
                "-n",
                target_store.NAMESPACE,
            ],
            input=raw,
        )

    monkeypatch.setattr(live, "owner_signature", test_signature)
    live.live_outbox.provision(tmp_path, guest.scope, db_roles["admin"])
    return SimpleNamespace(
        guest=guest, journal=live.Journal(tmp_path, guest.scope), clock=clock, key=key
    )


def test_recovery_persists_real_fixture_receipt_and_three_windows(rig):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    assert g.dispatches == 0 and g.observe()["fault"] == 1
    grant = data["grant"]
    receipt = live.approve(g, j, data, rig.key)
    assert receipt == g.observe(grant["proposal"]) and receipt["generation"] == 2
    assert live.observe_outcome(g, j, data) == "RESOLVED"
    assert live.observe_outcome(g, j, data) == "RESOLVED"
    assert len(j.events("RESOLVED")[0]["windows"]) == 3
    assert live.Journal(g.directory, g.scope).rows == j.rows
    with pytest.raises(ValueError, match="unresolved original"):
        live.propose(g, j, grant["proposal"])
    assert g.dispatches == 1


def test_persistent_requires_fresh_linked_compensation(rig):
    g, j = rig.guest, rig.journal
    g.persistent = True
    original = live.propose(g, j)
    receipt = live.approve(g, j, original, rig.key)
    with pytest.raises(ValueError, match="unresolved original"):
        live.propose(g, j, receipt["proposal"])
    assert live.observe_outcome(g, j, original) == "MANUAL"
    compensation = live.propose(g, j, receipt["proposal"])
    grant = compensation["grant"]
    assert grant["evidence"] == receipt["digest"]
    assert grant["parent_receipt_sha256"] == digest(canonical(receipt))
    assert g.observe()["fault"] == 0 and g.dispatches == 1
    live.approve(g, j, compensation, rig.key)
    assert g.observe()["fault"] == 1 and g.dispatches == 2
    assert live.observe_outcome(g, j, compensation) == "MANUAL"


def test_commit_before_lost_ack_reconciles_without_dispatch(rig):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    g.lose_ack = True
    receipt = live.approve(g, j, data, rig.key)
    assert receipt == g.observe(data["grant"]["proposal"])
    assert len(j.events("RECEIPT")) == 1
    assert live.observe_outcome(g, j, data) == "RESOLVED"
    assert g.dispatches == 1


def test_no_effect_after_decline_expiry_or_wrong_signer(rig, monkeypatch):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    rig.clock.sleep(301)
    with pytest.raises(PermissionError, match="expired"):
        live.approve(g, j, data, rig.key)
    new = live.propose(g, j)
    with monkeypatch.context() as patch:

        def refuse(*_):
            raise PermissionError("owner declined")

        patch.setattr(live, "owner_signature", refuse)
        with pytest.raises(PermissionError, match="declined"):
            live.approve(g, j, new, rig.key)
    with pytest.raises(ValueError, match="reviewed"):
        live.approve(g, j, new, rig.key)
    data = live.propose(g, j)
    monkeypatch.setattr(live, "owner_signature", lambda *_: b"invalid")
    with pytest.raises(subprocess.CalledProcessError):
        live.approve(g, j, data, rig.key)
    assert not j.events("APPROVED") and g.dispatches == 0


def test_receipt_mismatch_and_audit_corruption_fail_closed(rig, monkeypatch):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    receipt = live.approve(g, j, data, rig.key)
    original = g.observe
    monkeypatch.setattr(
        g,
        "observe",
        lambda proposal=None: (
            dict(receipt, digest="0" * 64) if proposal else original()
        ),
    )
    with pytest.raises(ValueError, match="receipt conflicts"):
        live.observe_outcome(g, j, data)
    assert not j.events("RESOLVED")
    lines = j.path.read_bytes().splitlines()
    row = json.loads(lines[0])
    row["data"]["generation"] = 99
    j.path.write_bytes(b"\n".join([canonical(row), *lines[1:]]) + b"\n")
    with pytest.raises(ValueError, match="audit integrity"):
        live.Journal(g.directory, g.scope)


def test_recovered_service_cannot_be_rolled_back(rig):
    g, j = rig.guest, rig.journal
    g.persistent = True
    original = live.propose(g, j)
    receipt = live.approve(g, j, original, rig.key)
    assert live.observe_outcome(g, j, original) == "MANUAL"
    compensation = live.propose(g, j, receipt["proposal"])
    g.persistent = False
    with pytest.raises(ValueError, match="rollback candidate cleared"):
        live.approve(g, j, compensation, rig.key)
    with pytest.raises(ValueError, match="rollback candidate cleared"):
        live.propose(g, j, receipt["proposal"])
    assert g.dispatches == 1 and g.observe()["fault"] == 0


def test_restore_proof_is_bound_to_original_scope_roles_and_archive(tmp_path):
    from research.experiments.p4.live_admission import create_file, restore_evidence

    guest = SimpleNamespace(
        directory=tmp_path,
        config={
            "tenant": str(uuid4()),
            "target": str(uuid4()),
            "incident": str(uuid4()),
            "approver_public_key": "test-public-key",
        },
    )
    archive = b"synthetic test archive"
    create_file(tmp_path / "stopped-state.sqlite3", archive)
    checksum = digest(archive)
    signer = digest(b"aegis-approver test-public-key\n")
    evidence = {
        "state": {k: guest.config[k] for k in live.SCOPE}
        | {"fault": 1, "generation": 1},
        "identities": [
            {
                "uid": uid,
                "gid": gid,
                "can_read": read,
                "can_write": write,
                "key_sha256": signer,
            }
            for uid, gid, read, write in [
                (10001, 10004, True, True),
                (10002, 10004, True, False),
                (10003, 10003, False, False),
            ]
        ],
        "unsigned_denied": True,
        "restarted": True,
        "stopped_restore": {
            "source_sha256": checksum,
            "restored_sha256": checksum,
            "bytes": len(archive),
        },
    }
    path = tmp_path / "guest-verification.json"
    create_file(path, canonical(evidence))
    assert restore_evidence(guest) == digest(canonical(evidence))
    evidence["identities"][2]["can_write"] = True
    path.write_bytes(canonical(evidence))
    with pytest.raises(ValueError, match="proof mismatch"):
        restore_evidence(guest)


def test_missing_raw_baseline_blocks_dispatch(rig):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    (g.directory / "evidence" / (data["windows"][0]["sha256"] + ".json")).unlink()
    with pytest.raises(FileNotFoundError):
        live.approve(g, j, data, rig.key)
    assert not j.events("DISPATCH_INTENT") and not g.dispatches


def test_committed_intent_recovers_projection_without_sending(rig, monkeypatch):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    prior = j.path.read_bytes()
    proposal = data["grant"]["proposal"]
    with monkeypatch.context() as patch:

        def interrupted(*_):
            raise OSError("simulated lost control commit acknowledgement")

        patch.setattr(live.live_outbox, "project", interrupted)
        with pytest.raises(OSError, match="acknowledgement"):
            live.approve(g, j, data, rig.key)
    assert j.path.read_bytes() == prior
    restored = live.Journal(g.directory, g.scope)
    assert (
        len(restored.events("APPROVED")) == len(restored.events("DISPATCH_INTENT")) == 1
    )
    assert restored.control is not None
    assert restored.control.packet(proposal)[0] == canonical(data["grant"])
    assert restored.path.read_bytes().startswith(prior)
    assert g.observe(proposal) is None and g.dispatches == 0
    with pytest.raises(ValueError, match="previously reviewed"):
        live.approve(g, restored, data, rig.key)
    with pytest.raises(ValueError, match="pending dispatch"):
        live.propose(g, restored)


def test_queue_failure_rolls_back_both_audit_rows(rig, db_roles):
    import psycopg
    from psycopg import sql

    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    before = j.path.read_bytes()
    # A write outage on only the queue leaves the two audit inserts in the
    # same failed transaction. No approved state may escape that transaction.
    with psycopg.connect(db_roles["admin"]) as admin:
        admin.execute(
            sql.SQL("REVOKE INSERT ON {} FROM {}").format(
                j.control.outbox, sql.Identifier(live.live_outbox.names(g.scope)[1])
            )
        )
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        live.approve(g, j, data, rig.key)
    restored = live.Journal(g.directory, g.scope)
    assert restored.rows == j.rows and j.path.read_bytes() == before
    assert not restored.events("APPROVED") and not restored.events("DISPATCH_INTENT")
    assert g.dispatches == 0


def test_policy_cannot_rewrite_audit_or_reuse_queue_nonce(rig):
    import psycopg
    from psycopg import sql

    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    live.approve(g, j, data, rig.key)
    c = j.control
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        psycopg.connect(c.dsn) as db,
    ):
        db.execute(sql.SQL("DELETE FROM {}").format(c.audit))
    with pytest.raises(psycopg.errors.UniqueViolation), psycopg.connect(c.dsn) as db:
        db.execute(
            sql.SQL("INSERT INTO {} SELECT * FROM {}").format(c.outbox, c.outbox)
        )
    assert len(j.events("DISPATCH_INTENT")) == 1 and g.dispatches == 1


def test_historical_trial_cannot_create_new_approval_without_control(rig):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    (g.directory / live.live_outbox.CONFIG).unlink()
    historical = live.Journal(g.directory, g.scope)
    with pytest.raises(PermissionError, match="policy registration"):
        live.propose(g, historical)
    with pytest.raises(PermissionError, match="policy registration"):
        live.approve(g, historical, data, rig.key)
    assert not historical.events("APPROVED") and g.dispatches == 0


def test_action_brief_and_no_receipt_timeout(rig, monkeypatch, capsys):
    g, j = rig.guest, rig.journal
    data = live.propose(g, j)
    live.show(data)
    screen = capsys.readouterr().out
    assert "60/60" in screen and "three healthy observer windows" in screen
    assert digest(canonical(data["grant"])) in screen

    def no_commit(*args):
        raise TimeoutError("no receipt")

    monkeypatch.setattr(g, "dispatch", no_commit)
    with pytest.raises(ValueError, match="uncertain"):
        live.approve(g, j, data, rig.key)
    restored = live.Journal(g.directory, g.scope)
    with pytest.raises(ValueError, match="pending dispatch"):
        live.propose(g, restored)
    with pytest.raises(ValueError, match="uncertain"):
        live.observe_outcome(g, restored, data)
    assert not restored.events("RESOLVED") and g.observe()["fault"] == 1
