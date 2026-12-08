# HTTP and tool interface contracts

Design namespace `/v1`. JSON UTF-8, schema rejects unknown fields, nonfinite numbers and duplicate keys. Identity and tenant come from the authenticated session. Resources must lie inside its scope. Mutating browser requests require a session-bound CSRF token and approved origin. Service principals use audience-bound credentials. The public replay has no write API.

| Method and path | Required request | Successful response |
|---|---|---|
| POST /v1/cases | Source registration ID, external case ID, revision, expected digest, allowlisted artifact handle. No arbitrary fetch URL | 202 accepted with case/job IDs and status URL. Identical replay returns same job. |
| GET /v1/incidents | Optional state and opaque cursor, limit 1–100 (default 25) | 200 items, next_cursor and snapshot watermark. Stable (created_at,id) order, cursor bound to tenant and filter. |
| GET /v1/incidents/{id} | Scoped ID, optional If-None-Match | 200 state, revision, candidates, evidence handles, coverage, permitted UI actions and ETag; 304 for matching ETag. |
| POST /v1/incidents/{id}/runs | Idempotency-Key, expected revision, allowed profile | 202 run ID, budget ceiling and status handle |
| GET /v1/runs/{id} or /v1/evidence/{id} | Scoped lookup | 200 run progress/termination or redacted versioned excerpt with offsets, timestamps and provenance |
| POST /v1/incidents/{id}/proposals | Tagged operation, scoped target, resource generation, supporting claim IDs and expected incident revision. For set_demo_fault require desired=false; for restore_demo_flag require parent_receipt_id and forbid client-supplied previous values | 201 proposal ID, immutable hash, policy revision, expiration and independent verification plan |
| POST /v1/proposals/{id}/decisions | Human session + CSRF, Idempotency-Key, If-Match, decision (approve/decline) and reviewed proposal hash | 201 authenticated decision record; approved dispatch is queued only after policy recheck |
| GET /v1/incidents/{id}/events | Tenant-bound cursor and limit | 200 ordered audit view, next cursor, redactions; optional SSE has same ACL and cursor rules |
| GET /v1/models/{id}/runs | Scoped cursor | 200 version, profile, split hash, metrics, costs and release status |
| POST /v1/resources/{id}/reconciliations | Authenticated reconciliation officer, expected generation, verifiable target receipt, independent observation and reason | 201 audited reconciliation. Missing or unverifiable proof keeps the resource locked. A new write requires a new proposal. |

Example decision body `{"decision":"approve","proposal_hash":"<sha256>"}`. A trusted response provides decision ID, proposal ID, incident revision and state. A graph node cannot impersonate this endpoint's human principal. Do not put approvals, bearer material or raw source data in URLs.

**Errors.** Common envelope `{"error":{"code":"revision_conflict","request_id":"…","retryable":false}}`. 400 malformed or invalid cursor, 401 missing identity, 403 unauthorized action on a visible resource, 404 missing or out-of-scope object, 409 conflicting idempotency key/state or competing decision, 410 expired visible proposal, 412 failed If-Match, 422 typed validation, 429 quota (Retry-After), 503 temporarily unavailable. Validation details contain field names and rules only. Correlation IDs support scoped audit lookup.

**Retries.** P1 case imports use the tenant/source/external-case/revision identity and exact registered content digest as their natural idempotency key. The route rejects a caller-supplied Idempotency-Key header. On routes declaring an explicit header, bind idempotency keys to tenant, actor, route and canonical request digest. Replay identical successful writes with the stored status/body, reject changed payloads, and retain dispatch deduplication for the target lifetime. Re-check current authorization even on cached responses. Precondition failures require reread. Async jobs persist terminal errors. Breaking changes require a new schema/API version; client and stored checkpoint compatibility both receive contract tests.

**Private tool contract.** Only registered read operations get a caller-supplied resource handle and bounded window/query; server derives tenant, permitted target, deadline and remaining budget. Return typed evidence references and truncation flags. The [agent contract](AGENT_ARCHITECTURE.md) specifies names and restrictions.

Resolve the restoration receipt server-side under the same tenant, resource and incident lineage. Verify its signature and durable effect, extract the prior flag value from it, bind the receipt digest and fresh target generation into a new proposal, and repeat independent approval and verification. An unrelated receipt or an attempted override of the prior value fails validation before a grant exists.

Incident detail and run status validate the current bearer registry, tenant/resource/source grant and scoped object after evidence resolution. Incident detail takes the mutable state and revision from that final scoped read, serializes the resulting representation and hashes its bytes for the conditional GET decision. Removal of the bearer returns 401, removal of the database grant returns 403, and a still-authorized reader reassigned to another resource receives 404 for the former object. These denials omit the ETag and carry the common no-store error envelope.
