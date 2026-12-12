# Requirements traceability

The separate [offset check](../research/experiments/stabilization/README.md) covers R04/R05 offline with tests/test_shift.py. Early reference support, late arrivals and shared failure handling remain separate from production ranking. Failed shifted calibration blocks promotion. The [handover](strategy/README.md) records existing boundaries and proposals only. No new product requirements or phase changes.

Arrival resilience adds offline R04/R05 coverage through research/experiments/resilience and tests/test_resilience.py. R13 response reuse and readiness isolation are asserted in tests/test_preview.py. tests/test_disaster_restore.py verifies owned partition integrity and restricted reads after recovery. No diagnostic candidate, graph dependency or private evidence enters the release bundle.

The advanced hardening milestone adds a private R04/R05 synthetic comparison in research/experiments/hardening, with cutoff, direction, abstention and archive checks in tests/test_hardening.py. R13 replay checks in tests/test_preview.py cover trace privacy, saturation, sink failure, response policy and import isolation. The scoped browser audit covers contrast and keyboard focus. No private operational or study interface is added to the seven-file deployment.

Engineering quality adds read-only diagnostics for R03/R05, navigation and chart inspection for R13, and separate negative tests for R09. See the [browser harness](../research/experiments/quality/README.md) and [deployment checks](PROTECTED_REPLAY.md). Hosted probes have no effect path.

The [protected replay](PROTECTED_REPLAY.md) exercises R03, R05 and R13 with three synthetic scenarios. Tests in tests/test_preview.py cover every selected minute, unauthorized scope, failure handling and rate recovery. Local R09–R12 and R14 controls remain isolated.

The P7 temporal study extends R04 detector evidence and the masked-topology study extends R05 localization evidence. Both use private generated fixtures and hold promotion separate from the existing T04/T05 product gates. Both protocols, quality/resource comparisons and rollback paths passed their bounded software gates. [P7 decision](P7_ADVANCED.md)

Status reflects the latest tested surface. See [native P1 evidence](LOCAL_FOUNDATION.md). A research spike can inform a choice but cannot pass the acceptance test for an integrated product.

| PRD | Component | Data or API contract | Phase | Test | Control | Metric | Product status |
|---|---|---|---|---|---|---|---|
| R01 | Case adapter | case_manifest, telemetry partitions | P1 | T01 | Data admission | case coverage | P1 passed, including concurrent imports |
| R02 | Normalizer | channel, window, sealed_label | P1 | T02 | Schema and split controls | eligible counts | P1 fixtures passed. Future model inputs pending |
| R03 | Detector | event, incident | P2 | T03 | Tenant scope | event F1, delay | [Scoped replay](LOCAL_FOUNDATION.md) at 75 s, deduplication, rollback and quiet case passed |
| R04 | Experiment runner | split manifest, model_run | P2 | T04 | Trusted artifacts | AUPRC, resource use | [38 development runs](P2_DEVELOPMENT.md), process RSS and reconstruction checks. Four-tick float32 and float64 controls now select the all-positive operating point. The frozen validation sets exclude that operating point under the alarm budget. [Audit](PROGRESS_AUDIT.md) |
| R05 | Ranker | candidate, evidence | P2 | T05 | Gold isolation | AC@K, MRR | [T05](P2_DEVELOPMENT.md) sealed synthetic replay, 12 cases, six candidates, renamed, prior and identity controls. Independent evaluation pending |
| R06 | Retriever | passage, query results | P3 | T06 | RLS and ACL | Recall@K, nDCG | [T06 local retrieval](../research/experiments/p3/README.md) measured. Closed lexical reads and exact reviewed cited IDs tested. Withdrawing a passage during response encoding suppresses both search handles and quoted evidence. Operator registration and revoked-copy rollback passed. Isolated macOS encoder packaging and ten artifact pins verified. Fresh Ubuntu CPU install and offline MiniLM smoke passed at 7752316. Grade intake and evaluator reads reject private packets under a Git worktree, including through a parent symlink. Digest replay, scoped BM25 metrics and empty-relevance abstention tested. Offline BM25, exact cosine and native fusion comparison tested with invented queries, including ties, lexical misses and revocation. Native pgvector and evaluator dense/fused orders matched on invented tie controls. Native search omits a changed passage even when its ID is reused. The evaluator binds the six document and passage identities to the scoped corpus registration and records digest tie order for replay. [AI MVP comparison](P3_AI_MVP.md) completed twice on eight complete pools. Human packet still blank |
| R07 | Agent worker | job, graph checkpoint | P3 | T07 | Scoped gateway | tool exactness, completion | [Native worker](LOCAL_FOUNDATION.md) restart, fenced retry and capacity tested. Bounded offline graph and terminal replay tested. Local HTTP submission, receipt replay and tenant capacity through report verified. V2 fixed five-attempt ceiling, fenced registry reads and process timeout tested. Concurrent report publication is covered for both HTTP profiles, including final read counts. Provider budget pending |
| R08 | Claim verifier | claim, evidence anchor | P3 | T08 | Evidence gate | unsupported rate, selective risk | [Scoped verifier](LOCAL_FOUNDATION.md) recomputes the observation and checks quote bytes. Offline REPORTED transition verified. T08 read-only event-time-only crossings, causal-path exclusion and inconclusive replay with missing or late latency verified. Final scope validation passed after partition resolution and on terminal replay. Both graph profiles preserve a report’s deadline abstention in HTTP status and replay. An unpublished observed run checks the verification deadline at entry and release. Historical support still requires valid partition bytes. Anchored latency and causal claims reject a citation withdrawn before the final checkpoint. Independent judge calibration remains open. [Audit](PROGRESS_AUDIT.md) |
| R09 | API and data layer | membership, scoped APIs | P1 | T09 | Tenant/session isolation | zero disclosures in suite | P1 DB and local API passed. P3 incident and run reads recheck the bearer, full grant and scoped object after assembly, including conditional GETs. Advancing a run during evidence assembly invalidates the old incident ETag. OIDC and later surfaces pending |
| R10 | Policy and approval API | proposal, approval, outbox | P4 | T10 | Exact human grant | denial count, effect count | Native owner signature verified on a denied trial. New PostgreSQL outbox and atomic consent tested. Exact native owner signature and scoped outbox verified for the recoverable trial. |
| R11 | Sandbox runner | dispatch, receipt | P4 | T11 | Least privilege | duplicate effects, latency | Read-only proof established no committed effect on the rejected native dispatch. Corrected guest verifier passed. Durable receipts verified for both recoveries and the generation-3 restoration. |
| R12 | Observer | health_window, verdict | P4 | T12 | Independent observer | false recovery, coverage | Independent guest identity signs windows and calculates a receipt-bound verdict. Three signed healthy native windows passed. Persistent recovery and its separately approved restoration both reached an attested MANUAL verdict. |
| R13 | Operator UI | incident detail, evidence, proposal | P5 | T13 | Inert rendering | task completion | Authenticated Chrome keyboard walkthroughs passed for both native verdicts and the compensation. Scoped denial, stale state and accessible evidence checks passed. |
| R14 | Audit/observability | audit_event, run_usage | P1/P5 | T14 | Audit isolation/redaction | gaps, billed tokens | Auditor verified both signed external checkpoints and rejected truncation. Audit outage, restart reconciliation, local trace redaction and usage projection verified. |
| R15 | Model registry | model_run, model_release | P5 | T15 | Artifact verification | reproducibility | MLflow version 1 → 2 → 1 digest rollback reproduced the fixed case with recorded lineage. Local release rehearsal accepted. |
| R16 | Evaluation and release | evaluation report, replay bundle | P6 | T16 | Release gate | paired differences | Private MVP passed under the approved amendment. Sealed A–G results, grouped intervals, failure accounting, cost ledger and passive replay reproduced. Scientific validation and external distribution remain gated. |
| R17 | SRE profile | deployment manifest, restore log | P4/P6 | T17 | Sandbox and backups | RSS, disk, RTO | Original M3 capacity and restored guest database verified. Recoverable guest passed. Generation-3 restoration, both durable receipts and disk reserve verified. P6 restored 38 private evidence files and matched each digest. The backup was on the same host. |
| R18 | Ingestion and egress broker | corpus policy, model request | P1/P3 | T18 | Data minimization | zero canary escapes | P1 schema, quarantine and canary passed. Local tool responses exclude unreviewed text and respect the 16 KiB wire cap. The offline graph passed a Python socket tripwire through CLI and child reads with tracing requested. T18 disposable passage purge, indexed-vector removal, scoped snapshot expiry and restore tombstones verified. Provider, encrypted backup and production retention pending |

[PRD](PRD.md) · [Canonical schema](SCHEMA.md) · [API](API_CONTRACTS.md) · [Acceptance tests](TEST_PLAN.md)

### Controlled release investigation · independent amendment

| Requirement | Existing boundary | Named verification |
|---|---|---|
| CR1 · 01–02 | R02, R14 · owned HTTP and SDK | propagation, rejection, measured count parity and shutdown |
| CR2 · 03 | R01, R02, R08 · immutable scope | duplicate, conflict, clock, late arrival, tamper and restart tests |
| CR3 · 04 | R03, R04, R08 · select or defer | [fixed live comparisons](../research/experiments/controlled/README.md) and counterevidence |
| CR4 · 05 | R09, R13 · local viewer only | authorization, keyboard, responsive layout, cited export and negative controls |
| CR5 · acceptance | R16–18 | resource, private archive, offline verification, PR and main CI |

### Industry integration · separate amendment

| Scope | Boundary | Acceptance |
|---|---|---|
| II1 | R01, R02, R09 · onboarding and sources | Restricted configuration, query range, deployment identity, failure and privacy tests |
| II2 | R03, R04, R08 · comparison and context | Arrival, replay, grounded questions, conflicts, observed edges and historical cut tests |
| II3 | R13, R14 · experience | Authenticated Chrome journey, steps, themes, narrow widths and export |
| II4 | R16–18 · evaluation | [Preregistration](../research/experiments/responders/PROTOCOL.md), dry run, resource measurements, release gates and limitations |

## Approved real-stack qualification after PR #15

[Owner scope and gates](../research/experiments/stack/PROTOCOL.md) retain existing defaults.

| Work | Requirements | Acceptance evidence |
|---|---|---|
| RS1 | R16–18 | Sustained resource and restart record |
| RS2 | R04–05 | Real scrapes, blinded inputs, signed versions and comparator |
| RS3 | R09, R14, R17 | Vendor boundaries, denial and failure handling |
| RS4 | R13–14, R16–18 | Walkthroughs, responder compatibility, browser and deployment checks |

### Owner-approved amendment · 13 December 2026

[Advanced diagnostics and product qualification](../research/experiments/diagnostics/PROTOCOL.md). AD1–2 cover R04–05 and R16 via blinded cuts, signed decisions and calibration checks. AD3 covers R09, R14 and R17 via credential denial and restart. AD4 covers R13–14 and R18 via browser, export, responder and release checks.

### Accepted amendment · 13 December 2026 after PR #17

[Cross-architecture diagnostic replication and complete product experience](../research/experiments/replication/PROTOCOL.md). XR1–2 map R04/05 and R16 to sealed ranking, risk, coverage and signed restoration. XR3 covers R09, R14, R17 through authorized pull checks. XR4 covers R13, R14 and R18 with browser, accessibility, export, release and study checks.

### Accepted amendment · 13 December 2026 after PR #18

[Internal completion and freeze](../research/experiments/completion/PROTOCOL.md). A maps R04/05 and R16 to signed paired comparisons. B/C cover R13/14 and R18 through local and protected browser checks. D covers R09–12 through the test signer, timeouts and historical observer review. E–G preserve CI, restoration and release controls. [Evidence](../research/experiments/completion/RESULTS.md) · [Handover](FINAL_HANDOVER.md).
