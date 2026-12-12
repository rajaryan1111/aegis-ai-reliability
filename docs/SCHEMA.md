# Schema and invariants

Proposed PostgreSQL control schema plus immutable Parquet telemetry. Times use UTC timestamptz. Preserve source timezone/unit, raw event time, nullable first observed arrival time, availability basis (measured, simulated or event_time_only), ingestion time, effective interval and source clock quality. Windows are half-open [start, end). Duration uses a monotonic timer inside one process. Never treat a file's modification time as incident onset.

All tenant-owned rows have non-null tenant_id. A local id is UUID. Composite primary/unique keys (tenant_id, id) and same-tenant foreign keys cover all relationships, including evidence, corpus, outbox and checkpoints. Derive tenant from trusted identity. Enforce scoped grants and row policies for SELECT and writes. Migration role owns tables; application roles cannot bypass RLS. Use transaction-local context with connection pooling. Index foreign keys and tenant-local query predicates.

| Entity | Identity and references | Constraints or index |
|---|---|---|
| tenant, principal, membership, resource | tenant and identity-provider subject; membership per principal/tenant/resource/role | Unique active scopes, explicit revocation, independent service principals |
| dataset_version, case_manifest, sealed_label | source URI, artifact hash, license snapshot; case references dataset and versioned service map | Unique tenant/source/case/revision; partition digest, split and quarantine reason. Label table restricted to evaluator, opaque case IDs used downstream |
| channel, observation partition | case, service/channel, unit, event time, value, mask, source sequence | Stable row key or source-specific dedup key, record clock offsets, missing/constant flags, min/max timestamps and row counts |
| incident, event, candidate | resource + case or live provenance; incident revision, detector/model revision | Index tenant/status/time/id; ordered score, tie policy, feature evidence refs and candidate-set version |
| corpus_doc, passage, evidence | immutable revision, ACL, hash, offsets/window, acquired_at and valid interval | Unique document/revision/span, distinct index per embedding dimension/revision; tenant/resource filters precede scoring |
| run, checkpoint, job | incident, thread ID, graph schema, parent job, revision, deadline, retry/usage counters, fence | Unique logical job and checkpoint sequence; index due_at/lease_expiry. Terminal reservations released exactly once |
| claim, claim_evidence | run, text, proposition kind, span(s), verdict, freshness, verifier version | Require evidence links for supported claims; contradiction and unknown explicit; FK scope shared; deferred validation before publication |
| proposal | incident, resource generation, action enum, closed args, policy revision, canonical hash, expires_at | Immutable after issue. Any edit requires a new proposal and fresh approval |
| approval, dispatch, receipt | proposal, authenticated approver, decision, time, consumed_at; target receipt keyed by dispatch | Unique effective decision/dispatch per proposal; single transaction compare state, consume, write outbox and audit |
| health_window, verdict | observer identity, source, baseline/pre/post window, count, health/guardrail thresholds | Observer cannot execute. Unique observation window/version. Require complete non-overlapping windows for recovered verdict |
| audit_event | per-tenant sequence, actor, correlation ID, prior hash, transition digest, timestamp | Append only, unique tenant/sequence, anchor externally for tamper detection |
| model_run, model_release, usage | split, feature/model/prompt and artifact hashes, metrics, tokens, model revision and price snapshot | Only registry owner promotes; record old/new alias and immutable version; unique meter key per attempt |

**Consistency.** A state transition compares expected revision, validates allowed source/target, and atomically appends an audit record. Hashes identify content; a verified decision still requires authenticated principal and ACL checks. Document deletions tombstone active retrieval entries and invalidate derived caches. Protected historical references resolve to an authorized tombstone after retention expiry. [Transitions](APP_FLOW.md) · [Data policy](DATA_POLICY.md)

### Owned investigation v1

The output of a trusted local adapter is one validated server observation with fixed service/revision, start and duration (ns), error bit, opaque trace, span and upstream span. The local ledger adds actual first arrival, caps unique span identities at 192 and rejects conflicts. No free-form attribute map, remote timestamp override or raw headers. A separate, optional checkout v2 event records rollout time and arrival. Each cut retains only starts before the cutoff and arrivals through it. A signed owner UUID, adapter version, comparison boundary, exact cutoff, marker and ordered entries form a content-addressed partition. The local format is an HMAC-SHA256 line followed by canonical JSON. A signed receipt binds partition and decision SHA-256 to case and version. Every re-read verifies both before reporting equality. Missing rows lead to explicit gaps. Append versions, never revise history. This private single-owner lab has no shared tenant or database service.

### Integration adapter v1

The source pair is normalized into bounded numeric recording rows and deployment events with input digests, terminal status and arrival clocks. Archive UUID, signed input, optional immutable OTel cut, UTC range and cutoff, source scope, parent receipt and resulting decision digest form one replay unit. A configured run can only import a verified earlier receipt with the same source scope. Up to 16 decisions and 128 KiB per input are admitted. Parent expiration or corruption blocks replay. Metric samples never produce parent IDs. [Predeclared checks](../research/experiments/integration/README.md)
