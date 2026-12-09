"""P1 lab provisioning must prove database identity, even on a private socket."""

import psycopg
import pytest
from psycopg.conninfo import make_conninfo


def test_login_cannot_claim_another_role(db_roles):
    with pytest.raises(psycopg.OperationalError):
        psycopg.connect(make_conninfo(db_roles["a_reader"], user="b_ingestor"))
    with psycopg.connect(db_roles["a_reader"]) as conn:
        assert conn.execute("SELECT session_user").fetchone() == ("a_reader",)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SET ROLE b_ingestor")


def test_private_cluster_lifecycle():
    import tempfile
    from pathlib import Path

    from aegis.lab import connections, control, initialize

    with tempfile.TemporaryDirectory(prefix="aegis-bootstrap-", dir="/tmp") as tmp:
        root = Path(tmp) / "lab"
        initialize(root)
        assert (root / "credentials.json").stat().st_mode & 0o077 == 0
        assert not (root / "init-password").exists()
        with pytest.raises(FileExistsError):
            initialize(root)
        control(root, "start")
        try:
            with psycopg.connect(connections(root)["admin"]) as conn:
                assert conn.execute("SHOW listen_addresses").fetchone() == ("",)
                assert conn.execute("SHOW password_encryption").fetchone() == (
                    "scram-sha-256",
                )
        finally:
            control(root, "stop")
