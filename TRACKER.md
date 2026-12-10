# Execution tracker

**Core MVP implementation across the two implementation PRs is estimated at 51.4%. P3 and P4 are open.** The independent human review has not started. The blank reviewer packet is ready. The corrected P1 and P2 heads include their own scoped fixes. Research PR #1 merged at `4743f11`. P1 and P2 are approved and merged into main. PR #4 targets main. [Reviewer instructions](research/experiments/p3/GRADING_INSTRUCTIONS.md) · [Audit](docs/PROGRESS_AUDIT.md)

### Phase progress across implementation branches

These are coarse milestone estimates as of 10 December 2026. The same rubric credits 0% before a phase delivers a tested implementation, 50% for a tested partial phase with open exit evidence, and 100% for its recorded local gate. P0 uses its separately reviewed research gate. Percentages describe the bounded phase scopes. Product-wide security, scientific generalization, merge and release each require their own evidence.

| Phase | Estimate | Gate evidence and remaining decision |
|---|---:|---|
| P0 · research | 100% | Conditional research gate reviewed and merged. Ten originals preserved. Source coverage and dataset admission limits remain recorded. [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 · foundation | 100% | Local registered import, replay, audit and restricted two-tenant fixtures passed. Owner-approved PR #2 merged at `7d6bdec`. [Native lab](docs/LOCAL_FOUNDATION.md) |
| P2 · models | 100% | Local T03–T05 gate passed, including 38 archived configurations and 12 sealed prediction sets. PR #3 includes the tied-score correction. Owner-approved PR #3 merged at `f341135`. [P2 evidence](docs/P2_DEVELOPMENT.md) |
| P3 · retrieval and investigation | 50% | Scoped retrieval, restart, supported observation, abstention and the offline evaluator have executable evidence. Independent grades, measured comparison and owner disposition remain open. PR #4 is under development. [Protocol](research/experiments/p3/README.md) |
| P4 · incident loop | 50% | Tested partial phase on the approved offline branch. Fifteen database simulation tests cover consent, dispatch, observation, rollback and restore. Live T10–12/17, qualified isolation and owner acceptance remain pending. [P4 draft PR](https://github.com/rajaryan1111/aegis-ai-reliability/pull/5) |
| P5 · operator and lifecycle | 0% | Depends on P4. Operator walkthrough, lifecycle, audit anchor and restore evidence remain open. [Acceptance](docs/TEST_PLAN.md) |
| P6 · evaluation and release | 0% | Depends on P1–P5. Seven-arm evaluation, independent review and release evidence remain open. [Evaluation plan](docs/EVALUATION_PLAN.md) |
| P7 · optional extensions | 0% | Depends on reviewed P6. No optional study has passed its product gate. [Roadmap](docs/PHASES.md) |

The P1–P6 roadmap midpoint weights are 40, 50, 50, 50, 40 and 42.5 planned hours. Credited progress across both branches is (40 + 50 + 25 + 25) / 272.5 = **51.4%**. Each of P3 and P4 has tested partial implementation and open exit evidence. P0 and optional P7 sit outside the core denominator. Time spent and production readiness are unmeasured.

### Review and research status · 10 December

All three implementation PRs received a code and integration review against their own bases. The review covered contracts, authorization, failure handling, migrations, dependency locks and regression coverage. P1 and P2 have separate owner approvals. P3 awaits independent study evidence and its owner decision.

| PR and base | Engineering disposition | Owner or scientific decision |
|---|---|---|
| [#2](https://github.com/rajaryan1111/aegis-ai-reliability/pull/2) into main | Approved head `f5367a9`. Merge commit `7d6bdec` contained the reviewed tree. [Main CI](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48370327330) passed. | Local P1 scope accepted. Production identity, external audit and retention remain later gates. |
| [#3](https://github.com/rajaryan1111/aegis-ai-reliability/pull/3) into main | Head `d0f9e42` retained the reviewed P2 diff after retargeting. Fresh [PR CI](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48370464157) passed 52 tests. Merge commit `f341135` retained the same tree and passed [main CI](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48370981039). | Owner approved this exact P2 head. Held-out comparative effectiveness remains unvalidated. |
| [#4](https://github.com/rajaryan1111/aegis-ai-reliability/pull/4) against main | Reviewed offline graph, retrieval, evidence release and private scoring. Run submission rechecks the bearer after upload. Scoring requires the scoped registration and its deterministic document and passage IDs. | P3 acceptance remains open. Grade coverage is 0/48 independent judgments, covering 0/8 completed queries. Compare the three arms after eligibility and freezing, then record the owner's disposition. |

Review coverage is 3/3 PRs. Two phases received formal owner acceptance. The earlier 42.2% estimate preceded the P4 offline implementation. The 38 archived P2 configurations and 12 sealed prediction sets are separate from independent research validation. Later-phase eligibility and the zero-cost host alternatives are recorded in the [host assessment](docs/DEPLOYMENT.md#p4-host-assessment--9-december-2026).

### Verified milestones

**P3 gate review after `0ecbb10`.** The private handoff has 48 ungraded pairs and the original private manifest remains intact. The evaluator now propagates its selected temporary directory and the encoder checks the reserve on its actual staging volume before copying model bytes. Local verification passed 128 application/model, 13 graph and three pgvector tests. The manual diagnostic examples use separate output names. Use the [revision-specific intake directory](research/experiments/p3/README.md#prepare-the-owned-fixture-on-the-evaluation-mac) for the current checkout. Human grading, measured comparison and the owner decision remain open. P4 has its scenario and evidence specifications; live qualification is pending.

**Current checkpoint.** Main includes both approved merges. The P1 and P2 branches were retained. PR #4 targets the P2 merge on main. From a clean reviewed checkout on a qualified evaluation host, prepare the registered study inputs before collecting grades. The private workflow handles validated freeze, receipt binding, three-arm scoring and report publication after the evaluator confirms reviewer independence. The [host preflight and P4 scenarios](docs/DEPLOYMENT.md#read-only-preflight-and-post-gate-implementation-sequence) carry no phase credit.

The M3 passed the offline encoder package and model-file checks. After the approved cleanup, free space subsequently rose above 10.25 GiB. The socket-only lab was initialized and the six registered passages independently read through its scoped reader. Two preparations returned the same incident and manifest. At `9816b14`, 121 local core tests, 13 graph tests and three pgvector tests passed. Both [push CI](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48492781669) and [PR CI](https://github.com/rajaryan1111/aegis-ai-reliability/actions/runs/48492789671) passed. Preserve the lab and the analysis revision in the owner-only study manifest. Use the [scoring commands](research/experiments/p3/README.md#prepare-the-owned-fixture-on-the-evaluation-mac) after genuine intake. The weighted estimate remains 115/272.5 (42.2%).

The blank two-file reviewer ZIP was verified against the `445b575` source files and copied to durable owner-only storage outside Git. The reviewer has yet to be arranged. The [private handoff instructions](research/experiments/p3/README.md#evaluator-handoff) cover recording evaluation inputs before receiving grades. No implementation or scientific credit accrues from packaging or merge preparation.

| Milestone | Status | Evidence |
|---|---|---|
| R0–D2 | Reviewed and merged | [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 R01/R02 | Owned telemetry, strict schema, immutable Parquet, replay/conflict and snapshot verified | [Native foundation](docs/LOCAL_FOUNDATION.md) |
| P1 R09/R14/R18 | Bidirectional restricted-role and API isolation, transactional audit, label and canary checks passed in local scope | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) |
| P2 | T04 synthetic development comparison measured. T03 durable replay and API passed. T05 six-candidate sealed controls passed locally. Linux push and PR checks passed at 2a91187. | [Evaluation](docs/EVALUATION_PLAN.md) |
| P3 | R06 scoped lexical and exact dense pilot verified. T07 durable trigger read and restart verified. R08 observation and citation guards verified. Bounded LangGraph and terminal abstained report verified. Local HTTP submission, retry and admission through reporting passed. Three internal closed reads passed scoped PostgreSQL, causal-time, provenance and 16 KiB tests. V2 durable dispatch, timeout and upgrade from populated v1 passed. Operator corpus registration and cross-tenant/revocation checks passed. The blank retrieval template is pinned. The completed grades and private intake receipt are pending. The separate macOS ARM64 encoder environment passed a clean hash-locked install and offline inference. The private grading intake checks exact pairs and freezes the submitted bytes. Scoped BM25 evaluation passed synthetic metric and revocation checks. Linux CPU packaging and the offline 384-dimensional smoke passed on Ubuntu 24.04. T08 labelled event-time-only replay and operational exclusion passed locally. The offline three-arm scorer passed the real CPU encoder path, scope recheck and synthetic ranking controls. Causal replay coverage controls verified quiet, inconclusive and breach outcomes. Final incident/run reads, unanchored observations and terminal replay passed in-flight scope-change controls. A native pgvector parity control and a zero-model offline egress control passed. Scoped passage search and evidence reads now discard an encoded response if its reviewed inputs changed before release. Both graph profiles preserve deadline-induced terminal observation abstention on run GET and replay. The verifier skips partition work for unpublished observations already past deadline and suppresses support if the deadline passes during the read. Run polling preserves pre-observation progress or returns the final read count with a published report. Grade intake and evaluator reads reject packet locations in ordinary and linked Git worktrees. At claim release, withdrawal of a cited passage suppresses both reference validity and observation support. The eight study queries await independent human grades. | [Retrieval evidence](research/experiments/p3/README.md) |
| P4–P7 | Pending eligibility. External mutations, paid inference, deployment and publication disabled. | [Roadmap](docs/PHASES.md) |

Latest verified merged implementation: f34113560dfda701c1723edf34a4c89008fd42f8. The first implementation branch checkpoint contains the P1 evidence.

P1 originally verified at c3b1928. P2 [protocol and results](docs/P2_DEVELOPMENT.md) on codex/p2-causal-baselines. No final cohort evaluated.

PR #2 review corrected request scope and upload authorization, retryable storage failures, and directory durability. The CI checkout action now uses its pinned Node 24 runtime. Owner integration review passed.

PR #3 review brought the all-positive threshold, coverage and archival replay guards, and incident response authorization to the P2 branch. Keep the archived development measurements. Both scoped software gates received owner approval.

**Active human handoff.** The prepared private study and its evaluator are pinned to `d5d9044`. Later documentation updates do not supersede this analysis revision. The packet contains 48 blank rows, and intake awaits the independent return. The [reviewer alternatives](research/experiments/p3/README.md#if-a-reviewer-is-hard-to-find) are proposals only. Phase credit remains P3 50%, P4 0%, weighted core 42.2%.

At 6cdfec8 the [SciFact study and offline P4 amendment](docs/P3_PUBLIC_BENCHMARK_AND_P4_AMENDMENT.md) were proposed for one owner decision. Neither public rankings nor offline P4 implementation have begun under the proposal. The current phase gates and 42.2% core estimate continue to apply until the owner acts.

**Owner approved A and B as written at ec6701d.** The [external SciFact study](research/experiments/scifact/README.md) completed at ce0ea58 with all three arms. The local AEGIS qrels and final P3 decision are pending. Offline P4 software is now eligible on its own branch. Original live admission, P3/P4 phase acceptance, installations and merges retain their gates.

The P4 receipt and restore review extends the simulated evidence without satisfying a live exit gate. The owner authorized a synthetic read-only P5 operator view. Its approval alone carries no implementation credit. P6 and P7 retain their existing dependencies.
