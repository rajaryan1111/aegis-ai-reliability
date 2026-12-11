"""Preparation must distinguish a working target verifier from blanket denial."""

import subprocess
from types import SimpleNamespace

import pytest

from research.experiments.p4 import guest_prepare


@pytest.mark.parametrize("result", [b"", b"unexpected", None])
def test_preparation_requires_target_openssh_principal(monkeypatch, result):
    scope = {"tenant": "t", "target": "r", "incident": "i"}
    guest = SimpleNamespace(
        config=scope,
        name="test-guest",
        observe=lambda: {**scope, "generation": 1, "fault": 1},
    )

    def invoke(*args):
        assert args == (
            "exec",
            "--user",
            guest_prepare.TARGET,
            guest.name,
            "/usr/bin/ssh-keygen",
            "-Y",
            "match-principals",
            "-I",
            "aegis-approver",
            "-f",
            "/etc/aegis-target/allowed_signers",
        )
        if result is None:
            raise subprocess.CalledProcessError(255, args)
        return result

    monkeypatch.setattr(guest_prepare, "output", invoke)
    with pytest.raises((ValueError, subprocess.CalledProcessError)):
        guest_prepare.check_guest(guest)
