# Execution tracker

**P3 is active. P1 and P2 passed their local software gates.** The [8 December progress audit](docs/PROGRESS_AUDIT.md) estimates 42% of core MVP implementation on this branch. Final evidence-release checks and the P2 tied-score correction passed locally. The [reviewer packet](research/experiments/p3/GRADING_INSTRUCTIONS.md) awaits independent grading. P3 gate review is pending. Research PR #1 merged at 4743f11. The original research branch is preserved at 18dc90a. Active branch codex/p3-scoped-retrieval.

| Milestone | Status | Evidence |
|---|---|---|
| R0–D2 | Reviewed and merged | [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 R01/R02 | Owned telemetry, strict schema, immutable Parquet, replay/conflict and snapshot verified | [Native foundation](docs/LOCAL_FOUNDATION.md) |
| P1 R09/R14/R18 | Bidirectional restricted-role and API isolation, transactional audit, label and canary checks passed in local scope | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) |
| P2 | T04 synthetic development comparison measured. T03 durable replay and API passed. T05 six-candidate sealed controls passed locally. Linux push and PR checks passed at 2a91187. | [Evaluation](docs/EVALUATION_PLAN.md) |
| P3 | R06 scoped lexical and exact dense pilot verified. T07 durable trigger read and restart verified. R08 observation and citation guards verified. Bounded LangGraph and terminal abstained report verified. Local HTTP submission, retry and admission through reporting passed. Three internal closed reads passed scoped PostgreSQL, causal-time, provenance and 16 KiB tests. V2 durable dispatch, timeout and upgrade from populated v1 passed. Operator corpus registration and cross-tenant/revocation checks passed. The independent retrieval packet is frozen. The separate macOS ARM64 encoder environment passed a clean hash-locked install and offline inference. The private grading intake checks exact pairs and freezes the submitted bytes. Scoped BM25 evaluation passed synthetic metric and revocation checks. Linux CPU packaging and the offline 384-dimensional smoke passed on Ubuntu 24.04. T08 labelled event-time-only replay and operational exclusion passed locally. The offline three-arm scorer passed the real CPU encoder path, scope recheck and synthetic ranking controls. Causal replay coverage controls verified quiet, inconclusive and breach outcomes. Final incident/run reads, unanchored observations and terminal replay passed in-flight scope-change controls. A native pgvector parity control and a zero-model offline egress control passed. The eight study queries await independent human grades. | [Retrieval evidence](research/experiments/p3/README.md) |
| P4–P7 | Pending eligibility. External mutations, paid inference, deployment and publication disabled. | [Roadmap](docs/PHASES.md) |

Latest verified merged foundation: 4743f1198d47d7df0fb13b31bae2061fd5be8753. The first implementation branch checkpoint contains the P1 evidence.

P1 verified at c3b1928. P2 [protocol and results](docs/P2_DEVELOPMENT.md) on codex/p2-causal-baselines. No final cohort evaluated.
