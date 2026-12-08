# Requirements traceability

Status reflects the latest tested surface. See [native P1 evidence](LOCAL_FOUNDATION.md). A research spike can inform a choice but cannot pass the acceptance test for an integrated product.

| PRD | Component | Data or API contract | Phase | Test | Control | Metric | Product status |
|---|---|---|---|---|---|---|---|
| R01 | Case adapter | case_manifest, telemetry partitions | P1 | T01 | Data admission | case coverage | P1 passed, including concurrent imports |
| R02 | Normalizer | channel, window, sealed_label | P1 | T02 | Schema and split controls | eligible counts | P1 fixtures passed. Future model inputs pending |
| R03 | Detector | event, incident | P2 | T03 | Tenant scope | event F1, delay | [Scoped replay](LOCAL_FOUNDATION.md) at 75 s, deduplication, rollback and quiet case passed |
| R04 | Experiment runner | split manifest, model_run | P2 | T04 | Trusted artifacts | AUPRC, resource use | [38 development runs](P2_DEVELOPMENT.md), process RSS and reconstruction checks. Four-tick float32 and float64 controls now select the all-positive operating point. The frozen validation sets exclude that operating point under the alarm budget. [Audit](PROGRESS_AUDIT.md) |
| R05 | Ranker | candidate, evidence | P2 | T05 | Gold isolation | AC@K, MRR | [T05](P2_DEVELOPMENT.md) sealed synthetic replay, 12 cases, six candidates, renamed, prior and identity controls. Independent evaluation pending |
| R06 | Retriever | passage, query results | P3 | T06 | RLS and ACL | Recall@K, nDCG | [T06 local retrieval](../research/experiments/p3/README.md) measured. Closed lexical reads and exact reviewed cited IDs tested. Operator registration and revoked-copy rollback passed. Isolated macOS encoder packaging and ten artifact pins verified. Fresh Ubuntu CPU install and offline MiniLM smoke passed at 7752316. Grade intake, digest replay, scoped BM25 metrics and empty-relevance abstention tested. Offline BM25, exact cosine and native fusion comparison tested with invented queries, including ties, lexical misses and revocation. Native pgvector and evaluator dense/fused orders matched on invented tie controls. Forty-eight query–passage pairs await independent grades |
| R07 | Agent worker | job, graph checkpoint | P3 | T07 | Scoped gateway | tool exactness, completion | [Native worker](LOCAL_FOUNDATION.md) restart, fenced retry and capacity tested. Bounded offline graph and terminal replay tested. Local HTTP submission, receipt replay and tenant capacity through report verified. V2 fixed five-attempt ceiling, fenced registry reads and process timeout tested. Provider budget pending |
| R08 | Claim verifier | claim, evidence anchor | P3 | T08 | Evidence gate | unsupported rate, selective risk | [Scoped verifier](LOCAL_FOUNDATION.md) recomputes the observation and checks quote bytes. Offline REPORTED transition verified. T08 read-only event-time-only crossings, causal-path exclusion and inconclusive replay with missing or late latency verified. Final scope validation passed after partition resolution and on terminal replay. Independent judge calibration remains open. [Audit](PROGRESS_AUDIT.md) |
| R09 | API and data layer | membership, scoped APIs | P1 | T09 | Tenant/session isolation | zero disclosures in suite | P1 DB and local API passed. P3 incident and run reads recheck the bearer, full grant and scoped object after assembly, including conditional GETs. Advancing a run during evidence assembly invalidates the old incident ETag. OIDC and later surfaces pending |
| R10 | Policy and approval API | proposal, approval, outbox | P4 | T10 | Exact human grant | denial count, effect count | Specified, unimplemented |
| R11 | Sandbox runner | dispatch, receipt | P4 | T11 | Least privilege | duplicate effects, latency | Specified, unimplemented |
| R12 | Observer | health_window, verdict | P4 | T12 | Independent observer | false recovery, coverage | Specified, unimplemented |
| R13 | Operator UI | incident detail, evidence, proposal | P5 | T13 | Inert rendering | task completion | Specified, unimplemented |
| R14 | Audit/observability | audit_event, run_usage | P1/P5 | T14 | Audit isolation/redaction | gaps, billed tokens | P1 DB chain and rollback passed. External anchor and tracing pending |
| R15 | Model registry | model_run, model_release | P5 | T15 | Artifact verification | reproducibility | Specified, unimplemented |
| R16 | Evaluation and release | evaluation report, replay bundle | P6 | T16 | Release gate | paired differences | Specified, unimplemented |
| R17 | SRE profile | deployment manifest, restore log | P4/P6 | T17 | Sandbox and backups | RSS, disk, RTO | Specified, unimplemented |
| R18 | Ingestion and egress broker | corpus policy, model request | P1/P3 | T18 | Data minimization | zero canary escapes | P1 schema, quarantine and canary passed. Local tool responses exclude unreviewed text and respect the 16 KiB wire cap. The offline graph passed a Python socket tripwire through CLI and child reads with tracing requested. Provider, retention and backups pending |

[PRD](PRD.md) · [Canonical schema](SCHEMA.md) · [API](API_CONTRACTS.md) · [Acceptance tests](TEST_PLAN.md)
