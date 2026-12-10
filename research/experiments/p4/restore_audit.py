"""Read and check one synthetic tenant's audit chain before or after pg_restore."""

import hashlib
import json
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
