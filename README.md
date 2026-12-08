# AEGIS — AI Reliability Intelligence Platform

Detect. Diagnose. Verify. Recover.

AEGIS is a research and design project for investigating service incidents. The planned workflow combines telemetry detection, root-cause ranking and retrieval of supporting evidence, followed by a bounded investigation and, on an owned sandbox, a human-approved action with independent health verification.

**P3 is active on the implementation branch.** The local lab imports registered synthetic telemetry, detects and ranks an incident, and produces a read-only investigation report. Independent retrieval grading and the operator-to-recovery loop remain open. [Verified progress](docs/PROGRESS_AUDIT.md) [Startup and tests](docs/LOCAL_FOUNDATION.md)

| Explore | Evidence |
|---|---|
| Start with the decision | [Readiness audit](docs/PRE_IMPLEMENTATION_AUDIT.md), [roadmap](docs/PHASES.md), [current checkpoint](TRACKER.md) |
| Inspect the research | [Research index](research/README.md), [synthesis](research/FINAL_RESEARCH_SYNTHESIS.md), [claim corrections](research/verification/ERRATA.md) |
| Reproduce existing work | [Dataset sample and commands](research/experiments/datasets/README.md), [native feasibility probes](research/experiments/feasibility/README.md) |
| Read the contracts | [Documentation index](docs/README.md), [architecture](docs/ARCHITECTURE.md), [scientific protocol](docs/EVALUATION_PLAN.md) |

The MVP covers one governed incident path, classical and neural comparison, hybrid retrieval, scoped investigation, an operator review and recovery observation. Advanced experiments include alternate temporal and graph models, additional local providers and remote tool integration. The 8 GiB laptop supports bounded sequential probes. Integrated resource use, Docker operation, performance on an untouched test cohort and customer outcomes remain unverified.
