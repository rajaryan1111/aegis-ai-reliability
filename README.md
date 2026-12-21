# AEGIS — AI Reliability Intelligence Platform

**[Protected demo guide](docs/PROTECTED_REPLAY.md)** · [Developer portfolio](https://raj-aryan-portfolio-nine.vercel.app/). Hosted replay requires authorized access; no public access link is published.


[Release guide and quick start](docs/FINAL_HANDOVER.md) · [Read-only pilot checklist](docs/PILOT_READINESS.md)

[Two-minute protected walkthrough](docs/PROTECTED_REPLAY.md#investigate-a-recorded-rollout) · [Where exclusive time fails](research/experiments/replication/RESULTS.md) · [Independent reader kit](docs/READER_QUALIFICATION.md)

[Compare two incidents](docs/STACK.md#compare-two-recorded-decisions) · [Release attribution, coverage and limits](research/experiments/diagnostics/RESULTS.md)

**[Real-stack walkthrough](docs/STACK.md)** · [Connect your sources](docs/INTEGRATION.md) · [Measured results and limitations](research/experiments/stack/RESULTS.md) · [Responder study toolkit](research/experiments/responders/README.md)

AEGIS helps engineers decide whether to inspect a release, a dependency or a gap in monitoring. The read-only workspace connects bounded Prometheus recordings and GitHub deployment statuses, links out to Grafana and explains the evidence behind a next check.

```sh
uv run --locked --no-dev --group live python -m aegis.live demo
```

The demo uses real local OpenTelemetry traffic and simulated provider APIs. Open the printed loopback URL with the temporary local code. Compare cases 1 and 2, then inspect the two versions of case 6. No cloud credentials or paid service required.

For actual monitoring, the [Apple Silicon lab](docs/STACK.md#native-lab-setup) starts official Prometheus and optional Grafana. A separate owned GitHub deployment test recorded a failed canary, a successful revision and shutdown. The protected viewer offers a synthetic replay and four recorded comparisons from published controlled measurements. In a separate five-graph study, the first-ranked component was correct in 50/50 eligible cases, yet the rule missed ten weak faults and misread ten shared waits. That rule stays offline.

[Original controlled checkout comparison](docs/CONTROLLED_RELEASE.md) · [First acceptance results](research/experiments/controlled/RESULTS.md)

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
