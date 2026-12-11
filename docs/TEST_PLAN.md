# Product verification

The table defines acceptance for T01–T18. The [traceability matrix](REQUIREMENTS_TRACEABILITY.md) identifies which checks have passed and which surfaces remain open. Unit and property fixtures cover normalization, hashing, metrics and routing. Contract and integration tests exercise HTTP responses, real database roles and durable state. The planned browser tests use two isolated principals. Live security and performance tests require an authorized isolated host.

| ID | Requirement | Acceptance test and observable result |
|---|---|---|
| T01 | R01 | Import identical bytes twice, then conflicting bytes for the same source identity. Expect one logical case, an explicit conflict on mismatch and matching row hashes. |
| T02 | R02 | Feed a timezone mismatch, duplicate window, constant channel and unknown unit. Retain known constant/zero channels with masks. Quarantine ambiguous required mappings or invalid time units, record reasons and spy on serialized ranker and RAG inputs to assert zero gold fields. |
| T03 | R03 | Replay a labelled fixture in time order. Detect within the declared window, emit one deduplicated incident, and count quiet-period false alarms. |
| T04 | R04 | Recreate split and features from hashes, train at least one sklearn and one small torch baseline with fixed seeds, publish every outcome and cost within budget. |
| T05 | R05 | Score all eligible services on sealed cases against prior-only, name-only and max-deviation controls; report metric, candidate count and per-system results. |
| T06 | R06 | Seed lexical-only, semantic and inaccessible matches. Compare BM25, dense and fusion with qrels; require zero returned or cited cross-scope IDs. |
| T07 | R07 | Interrupt before a read, restart worker, deliver resume twice. Assert one logical run and persisted budgets; cap every branch, including provider failure. |
| T08 | R08 | Verify missing arrival times permit only labelled archival replay, and delayed telemetry is excluded from all arms and offline runs reach a read-only REPORTED state. Use blind supported, contradicted, stale and unrelated citations. Reject unresolved/unauthorized IDs and abstain when support or freshness fails. |
| T09 | R09 | Exercise the role matrix with two tenants, through API, DB, retrieval, SSE/poll and retries. Wrong-scope objects remain unreadable and unwritable. |
| T10 | R10 | Try expired, changed target/params/policy, unauthorized approver and concurrent duplicate consumption. Only the eligible exact proposal yields one durable dispatch. |
| T11 | R11 | Exercise one fixed action against an isolated fixture. Check no external egress, host mount or generic command surface; crash before and after target-local transaction commit and reconcile the durable key, state and receipt. |
| T12 | R12 | Use a successful receipt with unhealthy signals, missing measurements and proven healthy windows. Forged reconciliation proof and unauthorized officers cannot unlock the resource. A separate rollback grant binds the stored prior value and requires a fresh observer verdict. Only the healthy fixture resolves; timeout enters manual review or approved rollback. |
| T13 | R13 | Navigate by keyboard from timeline to evidence and decision; test uncertain, empty, denied and stale states, screen reader labels and table equivalents. |
| T14 | R14 | Reconcile transition IDs after restart, detect an altered chain against an independent checkpoint and deny new effects on audit outage. Confirm canaries absent from traces. |
| T15 | R15 | Load a known artifact from a digest, change the approved alias, then revert and replay a fixed case. Assert exact model/split/prompt provenance. |
| T16 | R16 | Publish all eligible and failed cases for seven arms with appropriate task denominators, uncertainty and costs. Replay cannot reach a mutation interface; live recovery has observer evidence. |
| T17 | R17 | On a supported runner measure cold start, steady and peak usage. Restore a backup, reconcile in-flight work and demonstrate one isolated action with manual recovery path. |
| T18 | R18 | Plant a synthetic canary in telemetry. Assert exclusion from provider payloads, logs and replay; expire the record and verify index invalidation and backup expiry policy. |

Regression fixtures include a column alias across two systems, a zero-MAD metric, repeated delivery, expired checkpointer lease, stale evidence, Unix seconds versus milliseconds, cross-tenant IDs, embedding version mismatch, offline provider and a health probe reporting no observations. Store typed expected outcomes and aggregate counts. Verify bytes and schema before comparing numeric tolerances. Add a fixture for every previously accepted defect.

For deployment acceptance, record pinned dependencies, migration status, browser version, fixture digest, node count and resource profile. Gate release on the applicable test IDs, documented residual risk and the security cases. Store sanitized artifacts with the evaluated commit. A failed live test prevents a live capability claim. [Security tests](THREAT_MODEL.md) · [Scientific evaluation](EVALUATION_PLAN.md)

For T10/T12 send a restore request with a receipt from a different target, then one with a client-supplied prior value. Verify both yield no dispatch. With the valid same-target receipt, verify the proposed prior value is recovered server-side and a new operator grant and independent observation are required.
