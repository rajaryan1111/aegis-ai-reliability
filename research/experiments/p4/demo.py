"""Interactive, synthetic incident loop in a new socket-only temporary lab."""

import argparse
import secrets
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from aegis.lab import connections, control, initialize
from research.experiments.p4.simulation import DUTIES, provision, review


@contextmanager
def scenario(cluster):
    """A new disposable database and five separate unprivileged fixture logins."""
    name = "sim_" + uuid4().hex
    target = uuid4()
    base = connections(cluster)["admin"]
    with psycopg.connect(base, autocommit=True) as owner:
        owner.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(name)
            )
        )
    dsns = {"admin": make_conninfo(base, dbname=name)}
    users = {}
    with psycopg.connect(dsns["admin"], autocommit=True) as admin:
        for duty in DUTIES:
            login = duty + "_" + uuid4().hex
            password = secrets.token_urlsafe()
            admin.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(login), sql.Literal(password)
                )
            )
            users[duty] = login
            dsns[duty] = make_conninfo(dsns["admin"], user=login, password=password)
        provision(admin, target, uuid4(), uuid4(), users)
        yield target, dsns, admin, users


def call(dsns, duty, fun, *args):
    if fun not in DUTIES[duty]:
        raise ValueError("unknown fixture operation")
    with psycopg.connect(dsns[duty]) as db:
        query = sql.SQL("SELECT * FROM p4.{}({})").format(
            sql.Identifier(fun), sql.SQL(",").join(sql.Placeholder() for _ in args)
        )
        row = db.execute(query, args).fetchone()
        if row is None:
            raise ValueError("fixture operation returned no row")
        return row


def minute(s, m, healthy=True, traffic=100):
    target, dsns, admin, _ = s
    admin.execute(
        "UPDATE p4.target SET tick=%s WHERE id=%s AND tick<=%s", (m, target, m)
    )
    call(
        dsns,
        "observer",
        "observe",
        target,
        m,
        traffic,
        0 if healthy else 5,
        100 if healthy else 250,
        0,
    )


def run(s, unresolved, reviewer=review):
    t, d, _, _ = s
    for m in range(6):
        minute(s, m, m < 5)
    parent = None
    for start in (5, 10):
        k = call(d, "investigator", "propose", t, parent)[0]
        if reviewer(d["approver"], k) != "QUEUED":
            print("Simulation ended before dispatch.")
            return
        call(d, "runner", "dispatch", k)
        call(d, "officer", "reconcile", k)
        # Signals are specified by scenario, independent of the runner's receipt.
        verdict = "VERIFYING"
        for m in range(start + 1, start + 6):
            minute(s, m, not unresolved)
            verdict = call(d, "observer", "verdict", k)[0]
            if verdict != "VERIFYING":
                break
        print("Synthetic observer verdict", verdict)
        if verdict == "RESOLVED":
            return
        parent = k


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--unresolved",
        action="store_true",
        help="supply unhealthy observations and offer a separate rollback",
    )
    args = parser.parse_args()
    with TemporaryDirectory(prefix="p4-", dir="/tmp") as folder:
        root = Path(folder) / "lab"
        initialize(root)
        control(root, "start")
        try:
            with scenario(root) as s:
                run(s, args.unresolved)
        finally:
            control(root, "stop")


if __name__ == "__main__":
    main()
