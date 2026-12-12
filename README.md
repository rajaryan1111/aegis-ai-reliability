# AEGIS — AI Reliability Intelligence Platform

**[Investigate a checkout release locally](docs/CONTROLLED_RELEASE.md)** · [Measured results](research/experiments/controlled/RESULTS.md)

Run `uv sync --locked --no-dev --group live` and `uv run --no-sync python -m research.experiments.controlled demo`. The local read-only viewer compares checkout revisions using actual HTTP calls and linked OpenTelemetry spans. Faults and workloads are controlled. No paid services or recovery actions.

[Technical handover and product assessment](docs/strategy/README.md) · [Run locally](docs/strategy/handover.md) · [Proposed roadmap for review](docs/strategy/roadmap.md)

AEGIS detects latency incidents, ranks affected services and presents the evidence behind an investigation. The local operator workflow separates approval, execution and independent recovery checks. The private MVP and two approved P7 software studies passed their bounded gates. Independent scientific validation and public release remain open.

**[Protected replay](docs/PROTECTED_REPLAY.md)** runs the detector and ranker on three synthetic scenarios. Compare checkout at minutes 6 and 7 to see how the first breach changes the ranking. The [local operator](research/experiments/p5/README.md) keeps approvals and audit history on the trusted host.

| Explore | Evidence |
|---|---|
| Start with the decision | [Readiness audit](docs/PRE_IMPLEMENTATION_AUDIT.md), [roadmap](docs/PHASES.md), [current checkpoint](TRACKER.md) |
| Inspect the research | [Research index](research/README.md), [synthesis](research/FINAL_RESEARCH_SYNTHESIS.md), [claim corrections](research/verification/ERRATA.md) |
| Reproduce existing work | [Dataset sample and commands](research/experiments/datasets/README.md), [native feasibility probes](research/experiments/feasibility/README.md) |
| Read the contracts | [Documentation index](docs/README.md), [architecture](docs/ARCHITECTURE.md), [scientific protocol](docs/EVALUATION_PLAN.md) |

The [P7 comparison](docs/P7_ADVANCED.md) found no clear improvement from either primary challenger. Product defaults remain unchanged. [Current evidence](docs/WORKLOG.md) · [Native setup](docs/LOCAL_FOUNDATION.md)
