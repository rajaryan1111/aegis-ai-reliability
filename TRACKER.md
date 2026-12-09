# Execution tracker

**P1 native foundation passed local acceptance.** Research PR #1 merged at 4743f11. The original research branch is preserved at 18dc90a. Implementation branch: codex/native-foundation.

| Milestone | Status | Evidence |
|---|---|---|
| R0–D2 | Reviewed and merged | [Research tracker](research/RESEARCH_TRACKER.md) |
| P1 R01/R02 | Owned telemetry, strict schema, immutable Parquet, replay/conflict and snapshot verified | [Native foundation](docs/LOCAL_FOUNDATION.md) |
| P1 R09/R14/R18 | Bidirectional restricted-role and API isolation, transactional audit, label and canary checks passed in local scope | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) |
| P2 | Next. Build causal windows and a grouped development protocol before fitting baselines. One owned case cannot support held-out conclusions. | [Evaluation](docs/EVALUATION_PLAN.md) |
| P3–P7 | Pending eligibility. External mutations, paid inference, deployment and publication disabled. | [Roadmap](docs/PHASES.md) |

Latest verified merged foundation: 4743f1198d47d7df0fb13b31bae2061fd5be8753. The first implementation branch checkpoint contains the P1 evidence.

PR #2 review corrected request scope and upload authorization, retryable storage failures, and directory durability. The CI checkout action now uses its pinned Node 24 runtime. Owner integration review remains open.
