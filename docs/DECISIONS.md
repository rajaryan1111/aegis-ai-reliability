# Architecture decision register

Recorded 2026-12-06. Accepted decisions govern the design scope. Provisional choices require the stated validation before a capability is enabled. No entry asserts that application code exists.

| ID and status | Context and alternatives | Decision and evidence | Consequence, cost and reversal criterion | Requirements |
|---|---|---|---|---|
| ADR-01 accepted | An 8 GiB host and solo development constrain independently deployed pipeline services. Compare notebook, modular service or broker/cluster. | Modular Python service, PostgreSQL queue, separate identities for agent, policy, runner and observer. [Host](../research/verification/HARDWARE_AUDIT.md) | One store limits throughput. Split a service only after contention or isolation needs are measured. | R01, R07, R09–R12 |
| ADR-02 accepted | Raw, converted and simplified signals differ. Compare upstream loader or explicit adapter. | Versioned Parquet/manifest, DuckDB offline, specific artifact license and gold-isolated adapter. [Data audit](../research/verification/DATASET_AUDIT.md) | More validation work, stable comparisons. Replace the source on permission loss or insufficient eligible groups. | R01–R05, R18 |
| ADR-03 provisional | Need lexical identifiers plus semantic runbook matching. Compare dedicated vector service and relational exact search. | BM25 + exact pgvector, rank fusion and a pinned embedder. [Native test and constraints](../research/verification/COMPATIBILITY_REPORT.md) | Keep ACLs aligned in two indexes. Replace candidate embedder or search approach after filtered reference parity and qrel/latency evaluation. | R06, R08 |
| ADR-04 accepted | Text may be adversarial; tool correctness is imperfect. Compare free delegation with a single bounded graph. | Typed reads, external policy, exact human approval, fenced idempotent target and independent verifier. [Security evidence](../research/verification/SECURITY_RESEARCH.md) | Lower autonomy and more review. Any missing control disables writes. Revising this boundary requires a reviewed threat model and passing adversarial tests. | R07–R12, R14 |
| ADR-05 provisional | Resume across failures needs durability. Compare explicit state machine and LangGraph. | LangGraph adapter using durable scoped checkpoint storage; provider remains open. [Compatibility](../research/verification/COMPATIBILITY_REPORT.md) | SQLite experiment covers restart only. Switch to explicit transitions if target database isolation, replay or budgets fail. | R07, R10, R14 |
| ADR-06 accepted | Benchmark priors can dominate architecture. Compare arbitrary leaderboard targets with preregistered controls. | Use grouped temporal and transfer splits, matched comparisons, a neural experiment and explicit abstention. [Evidence](../research/verification/DATASET_AUDIT.md) · [preprint](https://arxiv.org/abs/2609.27069) | Smaller effective sample. Revise the design before test access if cluster counts make a contrast unevaluable. | R02–R05, R08, R16 |
| ADR-07 provisional | Native development, hosted infrastructure and container deployment have different costs. | Native analysis first. Isolate one live fixture and use sanitized replay for optional public presentation. [Resource gate](COST_AND_RESOURCE_BUDGET.md) | Requires a separate live host or authorized runtime. Reopen only on resource, sandbox and restore evidence. | R11–R14, R17 |
| ADR-08 accepted | Existing investigator products overlap. Compare broad feature parity with a verifiable incident story. | Require a complete inspectable operator workflow, comparative experiments, versioned release and honest limitations. [Synthesis](../research/FINAL_RESEARCH_SYNTHESIS.md) | Broad integrations deferred. Reconsider after observed operator needs and measured benefit. | R13–R18 |

The [technology matrix](../research/decisions/TECHNOLOGY_MATRIX.md) refines the decisions into competency, licensing, resource and acceptance constraints. [Pinned implementation review](../research/verification/REPOSITORY_AUDIT.md) · [Experimental candidates](../research/verification/COMPATIBILITY_REPORT.md)

On 11 December 2026 the owner restricted ADR-05's optional LangGraph implementation to isolated testing after the transitive orjson audit. The operational worker uses the explicit-transition alternative over the same scoped PostgreSQL nodes. BM25 remains the default. See the [runtime contract](LOCAL_FOUNDATION.md#offline-investigation-graph).

**ADR-09 accepted · 12 December 2026.** For the [owned investigation](../research/experiments/controlled/README.md) only, use three isolated HTTP listeners inside a single process, SDK in-memory collection and immutable owner-scoped local partitions. Reuse P1 publication and P2 ranking. The closed observation schema includes arrivals and trace edges absent from the offline fixture schema. Avoid a second database, network collector, new write route or change to registered imports. Local trust and a single writer do not qualify this adapter for tenant service. Revisit before any shared ingress.

**ADR-10 accepted · 12 December 2026.** The new single-owner CLI may read allowlisted service recordings and scoped deployment metadata. Keep credentials, URL selection and intake off the viewer. Store signed time-cut inputs beside measurements, bind source scope to each history and use the same statistical and abstention gates. Aggregates cannot substitute for parent spans. Use deterministic, cited questions and symptom retrieval without new model or action authority. Revisit before multi-user ingress.

### Real-stack qualification amendment · accepted 12 December 2026

Use the [bounded local protocol](../research/experiments/stack/PROTOCOL.md) to qualify
the existing adapters. Separate the owned controller's rollout clock from remote
status publication. Retain both sources' actual provenance. Do not turn the
read-only adapter into a deployment writer. No new trust or remediation rights.

### Owner-approved amendment · 13 December 2026

[Advanced diagnostics and product qualification](../research/experiments/diagnostics/PROTOCOL.md). Use the accepted trace engine with offline exclusive-time ranking only. Keep recorded receipts reproducible. Do not promote experimental scores or grant new authority.

### Accepted amendment · 13 December 2026 after PR #17

[Cross-architecture diagnostic replication and complete product experience](../research/experiments/replication/PROTOCOL.md). Measure the incremental value of child-interval union offline. Keep existing runtime decisions, scope, and seven-file hosting surface. Only published controlled aggregates may accompany synthetic examples.

### Accepted amendment · 13 December 2026 after PR #18

[Internal completion and freeze](../research/experiments/completion/PROTOCOL.md). Keep wait measurements in the isolated comparison. Use the existing scoped evidence and a bounded question list for review. No changes to native authority, hosting allowlist or operational inference. [Evidence](../research/experiments/completion/RESULTS.md) · [Handover](FINAL_HANDOVER.md).
