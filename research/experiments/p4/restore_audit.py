"""Read and check one synthetic tenant's audit chain before or after pg_restore."""

import hashlib
import json
import subprocess
from pathlib import Path
from uuid import UUID


def audit_checkpoint(db, tenant: UUID) -> tuple[int, str]:
    # The single SELECT observes a consistent PostgreSQL snapshot.
    rows = db.execute(
        """SELECT position,previous,hash,proposal,envelope_sha,receipt_sha,actor,event,
           (extract(epoch FROM at)*1000000)::bigint FROM p4.audit
           WHERE tenant=%s ORDER BY position""",
        (tenant,),
    )
    previous = "0" * 64
    position = 0
    for expected, (
        number,
        parent,
        digest,
        proposal,
        envelope,
        receipt,
        actor,
        event,
        us,
    ) in enumerate(rows, 1):
        record = {
            "previous": parent,
            "position": number,
            "tenant": str(tenant),
            "proposal": str(proposal),
            "envelope_sha": envelope,
            "receipt_sha": receipt,
            "actor": actor,
            "event": event,
            "time_us": us,
        }
        computed = hashlib.sha256(
            json.dumps(
                record, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode()
        ).hexdigest()
        if number != expected or parent != previous or computed != digest:
            raise ValueError("invalid_audit_chain")
        previous = digest
        position = number
    return position, previous


def checkpoint_bytes(db, tenant: UUID) -> bytes:
    position, digest = audit_checkpoint(db, tenant)
    if position == 0:
        raise ValueError("empty_audit")
    return f"aegis-p4-v1 {tenant} {position} {digest}\n".encode("ascii")


def sign_checkpoint(db, tenant: UUID, signer: Path) -> bytes:
    """The operator holds the signing key separately from the database."""
    return subprocess.run(
        ["ssh-keygen", "-Y", "sign", "-f", str(signer), "-n", "aegis-p4-audit"],
        input=checkpoint_bytes(db, tenant),
        stdout=subprocess.PIPE,
        check=True,
        timeout=10,
    ).stdout


def verify_restore(db, tenant: UUID, signers: Path, signature: Path) -> None:
    """Verify the complete restored history against a separately retained signature."""
    subprocess.run(
        [
            "ssh-keygen",
            "-Y",
            "verify",
            "-f",
            str(signers),
            "-I",
            "aegis-auditor",
            "-n",
            "aegis-p4-audit",
            "-s",
            str(signature),
        ],
        input=checkpoint_bytes(db, tenant),
        stdout=subprocess.PIPE,
        check=True,
        timeout=10,
    )
