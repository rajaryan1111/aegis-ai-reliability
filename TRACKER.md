# Execution tracker

**P1 native foundation passed local acceptance.** Research PR #1 merged at 4743f11. The original research branch is preserved at 18dc90a. Implementation branch: codex/native-foundation.

| Milestone | Status | Evidence |
|---|---|---|
| R0–D2 | Reviewed and merged | [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 R01/R02 | Owned telemetry, strict schema, immutable Parquet, replay/conflict and snapshot verified | [Native foundation](docs/LOCAL_FOUNDATION.md) |
| P1 R09/R14/R18 | Bidirectional restricted-role and API isolation, transactional audit, label and canary checks passed in local scope | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) |
| P2 | T04 synthetic development comparison measured. T03 durable replay and API passed. T05 six-candidate sealed controls passed locally. Check Linux reconstruction before advancing. | [Evaluation](docs/EVALUATION_PLAN.md) |
| P3–P7 | Pending eligibility. External mutations, paid inference, deployment and publication disabled. | [Roadmap](docs/PHASES.md) |

Latest verified merged foundation: 4743f1198d47d7df0fb13b31bae2061fd5be8753. The first implementation branch checkpoint contains the P1 evidence.

P1 verified at c3b1928. P2 [protocol and results](docs/P2_DEVELOPMENT.md) on codex/p2-causal-baselines. No final cohort evaluated.

PR #2 review corrected request scope and upload authorization, retryable storage failures, and directory durability. The CI checkout action now uses its pinned Node 24 runtime. Owner integration review remains open.

PR #3 review brought the all-positive threshold, coverage and archival replay guards, and incident response authorization to the P2 branch. Keep the archived development measurements. Owner approval of the stacked local software gates remains pending.
