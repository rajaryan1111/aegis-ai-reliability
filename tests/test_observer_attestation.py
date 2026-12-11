"""Independent observer decides from its measurements, receipt and signed grant."""

import subprocess

import pytest

from research.experiments.p4 import observer_attestation as observer


def history(errors):
    scope = {"tenant": "t", "target": "r", "incident": "i"}
    rows = []
    for minute, failed in enumerate([0] * 5 + [60] + errors):
        rows.append(
            dict(
                **scope,
                boot="one",
                generation=1 if minute < 6 else 2,
                start_ns=minute * observer.MINUTE,
                end_ns=(minute + 1) * observer.MINUTE,
                requests=60,
                errors=failed,
                p95_ms=5,
                guard=0,
                sha256=f"{minute:064x}",
            )
        )
    grant = dict(
        **scope,
        generation=1,
        evidence=observer.digest({"baseline": rows[:6], "latest": rows[5]}),
    )
    return grant, {"generation": 2, "applied_at": 360}, rows


@pytest.mark.parametrize(
    ("errors", "verdict"),
    [
        ([0, 0, 0], ("RESOLVED", "three_healthy_minutes")),
        ([60] * 5, ("MANUAL", "unresolved_at_deadline")),
        ([], ("MANUAL", "inconclusive_evidence")),
    ],
)
def test_decide_from_observer_owned_history(errors, verdict):
    grant, receipt, rows = history(errors)
    assert (
        observer.evaluate(grant, receipt, grant, rows, 11 * observer.MINUTE)[:2]
        == verdict
    )


def test_reject_baseline_substitution_or_short_verdict():
    grant, receipt, rows = history([0, 0])
    with pytest.raises(ValueError, match="pending"):
        observer.evaluate(grant, receipt, grant, rows, 8 * observer.MINUTE)
    rows[0]["p95_ms"] += 1
    with pytest.raises(ValueError, match="differs from consent"):
        observer.evaluate(grant, receipt, grant, rows, 11 * observer.MINUTE)


def test_window_signature_binds_scope_samples_and_protocol(tmp_path, monkeypatch):
    monkeypatch.setattr(observer, "DIRECTORY", tmp_path)
    subprocess.run(
        [
            "ssh-keygen",
            "-q",
            "-t",
            "ed25519",
            "-N",
            "",
            "-f",
            str(tmp_path / "identity"),
        ],
        check=True,
    )
    public = (tmp_path / "identity.pub").read_text().strip()
    data = {"tenant": "fixture", "samples_sha256": observer.digest([{"guard": 200}])}
    signature = observer.sign(observer.WINDOW, data)
    observer.verify(public, observer.WINDOW, data, signature)
    with pytest.raises(subprocess.CalledProcessError):
        observer.verify(
            public, observer.WINDOW, {**data, "tenant": "changed"}, signature
        )
    with pytest.raises(subprocess.CalledProcessError):
        observer.verify(public, observer.VERDICT, data, signature)
