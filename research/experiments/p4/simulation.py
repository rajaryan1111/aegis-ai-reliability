"""Terminal review and closed operations for the local PostgreSQL simulation."""

import argparse
import json
import os
from pathlib import Path
from typing import LiteralString, cast
from uuid import UUID

import psycopg
from psycopg import sql

from aegis.investigation import local_socket_dsn

DUTIES = {
    "viewer": ("visible_fixtures", "case_history"),
    "investigator": ("propose",),
    "approver": ("review", "decide"),
    "runner": ("dispatch",),
    "officer": ("reconcile",),
    "observer": ("observe", "verdict"),
}


def provision(db, target: UUID, tenant: UUID, incident: UUID, members: dict[str, str]):
    """Operator bootstrap in a dedicated empty scratch database with existing logins."""
    if set(members) not in (set(DUTIES), set(DUTIES) - {"viewer"}) or len(
        set(members.values())
    ) != len(members):
        raise ValueError("distinct scoped identities required")
    with db.transaction():
        if db.execute(
            "SELECT EXISTS(SELECT FROM pg_namespace WHERE nspname NOT IN ('information_schema','public') AND nspname NOT LIKE 'pg_%') OR EXISTS(SELECT FROM pg_class WHERE relnamespace='public'::regnamespace)"
        ).fetchone()[0]:
            raise ValueError("empty fixture database required")
        db.execute(
            cast(LiteralString, Path(__file__).with_name("fixture.sql").read_text())
        )
        if "viewer" in members:
            view_sql = Path(__file__).parent.parent / "p5" / "view.sql"
            db.execute(cast(LiteralString, view_sql.read_text()))
        db.execute(
            "INSERT INTO p4.target(id,tenant,incident) VALUES(%s,%s,%s)",
            (target, tenant, incident),
        )
        for duty, login in members.items():
            role = db.execute(
                "SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls OR NOT rolcanlogin FROM pg_roles WHERE rolname=%s",
                (login,),
            ).fetchone()
            if (
                role != (False,)
                or db.execute(
                    "SELECT pg_has_role(%s,datdba,'MEMBER') FROM pg_database WHERE datname=current_database()",
                    (login,),
                ).fetchone()[0]
                or db.execute(
                    "SELECT EXISTS(SELECT FROM pg_auth_members WHERE member=%s::regrole)",
                    (login,),
                ).fetchone()[0]
            ):
                raise ValueError("unprivileged fixture login required")
            db.execute("INSERT INTO p4.member VALUES(%s,%s,%s)", (login, target, duty))
            db.execute(
                sql.SQL("GRANT USAGE ON SCHEMA p4 TO {}").format(sql.Identifier(login))
            )
            for name in DUTIES[duty]:
                db.execute(
                    sql.SQL("GRANT EXECUTE ON FUNCTION p4.{} TO {}").format(
                        sql.Identifier(name), sql.Identifier(login)
                    )
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposal", type=UUID)
    args = parser.parse_args()
    print(review(os.environ["AEGIS_P4_APPROVER_DSN"], args.proposal))


def review(dsn, proposal):
    # The login supplied by the local operator is the approver, never an admin.
    with psycopg.connect(local_socket_dsn(dsn), autocommit=True) as db:
        row = db.execute("SELECT * FROM p4.review(%s)", (proposal,)).fetchone()
        assert row is not None
        envelope, digest, state = row
        print("OFFLINE SIMULATION — synthetic fixture only")
        print(json.dumps(envelope, indent=2, sort_keys=True))
        print("Digest", digest, "State", state)
        print(
            "Expected effect: change only the simulated flag. Recovery requires independent health windows."
        )
        print(
            "Rollback requires the recorded prior value and a separately approved restore proposal."
        )
        if state != "AWAITING_APPROVAL":
            return
        choice = input(
            "Type APPROVE or DECLINE for this exact proposal (Enter cancels): "
        )
        if choice not in ("APPROVE", "DECLINE"):
            return
        decision = db.execute(
            "SELECT p4.decide(%s,%s,%s)",
            (proposal, digest, choice == "APPROVE"),
        ).fetchone()
        if decision is None:
            raise ValueError("decision missing")
        return decision[0]


if __name__ == "__main__":
    main()
