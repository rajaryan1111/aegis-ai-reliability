# Execution tracker

**Core MVP implementation is estimated at 42%. P3 is open.** The independent human review has not started. The blank reviewer packet is ready. The P3 branch includes the evidence authorization and P2 threshold fixes. Research PR #1 merged at `4743f11`. Implementation PRs #2–4 remain stacked for review. [Reviewer instructions](research/experiments/p3/GRADING_INSTRUCTIONS.md) · [Audit](docs/PROGRESS_AUDIT.md)

### Phase progress on the implementation branch

These are coarse milestone estimates as of 9 December 2026. The same rubric credits 0% before a phase delivers a tested implementation, 50% for a tested partial phase with open exit evidence, and 100% for its recorded local gate. P0 uses its separately reviewed research gate. Percentages describe the bounded phase scopes. Product-wide security, scientific generalization, merge and release each require their own evidence.

| Phase | Estimate | Gate evidence and remaining decision |
|---|---:|---|
| P0 · research | 100% | Conditional research gate reviewed and merged. Ten originals preserved. Source coverage and dataset admission limits remain recorded. [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 · foundation | 100% | Local registered import, replay, audit and restricted two-tenant fixtures passed. Integration review remains open in PR #2. [Native lab](docs/LOCAL_FOUNDATION.md) |
| P2 · models | 100% | Local T03–T05 gate passed, including 38 archived configurations and 12 sealed prediction sets. The P3 branch includes the tied-score correction. Integration review remains open in PR #3. [P2 evidence](docs/P2_DEVELOPMENT.md) |
| P3 · retrieval and investigation | 50% | Scoped retrieval, restart, supported observation, abstention and the offline evaluator have executable evidence. Independent grades, measured comparison and owner disposition remain open. PR #4 is under development. [Protocol](research/experiments/p3/README.md) |
| P4 · incident loop | 0% | Depends on reviewed P3. Consent, isolated action, observer, reconciliation and rollback await T10–12/17. [Roadmap](docs/PHASES.md) |
| P5 · operator and lifecycle | 0% | Depends on P4. Operator walkthrough, lifecycle, audit anchor and restore evidence remain open. [Acceptance](docs/TEST_PLAN.md) |
| P6 · evaluation and release | 0% | Depends on P1–P5. Seven-arm evaluation, independent review and release evidence remain open. [Evaluation plan](docs/EVALUATION_PLAN.md) |
| P7 · optional extensions | 0% | Depends on reviewed P6. No optional study has passed its product gate. [Roadmap](docs/PHASES.md) |

The P1–P6 roadmap midpoint weights are 40, 50, 50, 50, 40 and 42.5 planned hours. Credited progress is (40 + 50 + 25) / 272.5 = **42.2%**, rounded to 42%. This carries forward the prior half-phase judgment for P3. P0 and optional P7 sit outside the core denominator. Time spent and production readiness are unmeasured.

### Verified milestones

| Milestone | Status | Evidence |
|---|---|---|
| R0–D2 | Reviewed and merged | [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 R01/R02 | Owned telemetry, strict schema, immutable Parquet, replay/conflict and snapshot verified | [Native foundation](docs/LOCAL_FOUNDATION.md) |
| P1 R09/R14/R18 | Bidirectional restricted-role and API isolation, transactional audit, label and canary checks passed in local scope | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) |
| P2 | T04 synthetic development comparison measured. T03 durable replay and API passed. T05 six-candidate sealed controls passed locally. Linux push and PR checks passed at 2a91187. | [Evaluation](docs/EVALUATION_PLAN.md) |
| P3 | R06 scoped lexical and exact dense pilot verified. T07 durable trigger read and restart verified. R08 observation and citation guards verified. Bounded LangGraph and terminal abstained report verified. Local HTTP submission, retry and admission through reporting passed. Three internal closed reads passed scoped PostgreSQL, causal-time, provenance and 16 KiB tests. V2 durable dispatch, timeout and upgrade from populated v1 passed. Operator corpus registration and cross-tenant/revocation checks passed. The blank retrieval template is pinned. The completed grades and private intake receipt are pending. The separate macOS ARM64 encoder environment passed a clean hash-locked install and offline inference. The private grading intake checks exact pairs and freezes the submitted bytes. Scoped BM25 evaluation passed synthetic metric and revocation checks. Linux CPU packaging and the offline 384-dimensional smoke passed on Ubuntu 24.04. T08 labelled event-time-only replay and operational exclusion passed locally. The offline three-arm scorer passed the real CPU encoder path, scope recheck and synthetic ranking controls. Causal replay coverage controls verified quiet, inconclusive and breach outcomes. Final incident/run reads, unanchored observations and terminal replay passed in-flight scope-change controls. A native pgvector parity control and a zero-model offline egress control passed. Scoped passage search and evidence reads now discard an encoded response if its reviewed inputs changed before release. Both graph profiles preserve deadline-induced terminal observation abstention on run GET and replay. The verifier skips partition work for unpublished observations already past deadline and suppresses support if the deadline passes during the read. Run polling preserves pre-observation progress or returns the final read count with a published report. Grade intake and evaluator reads reject packet locations in ordinary and linked Git worktrees. At claim release, withdrawal of a cited passage suppresses both reference validity and observation support. The eight study queries await independent human grades. | [Retrieval evidence](research/experiments/p3/README.md) |
| P4–P7 | Pending eligibility. External mutations, paid inference, deployment and publication disabled. | [Roadmap](docs/PHASES.md) |

Latest verified merged foundation: 4743f1198d47d7df0fb13b31bae2061fd5be8753. The first implementation branch checkpoint contains the P1 evidence.

P1 verified at c3b1928. P2 [protocol and results](docs/P2_DEVELOPMENT.md) on codex/p2-causal-baselines. No final cohort evaluated.
