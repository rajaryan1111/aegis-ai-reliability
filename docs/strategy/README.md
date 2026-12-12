# AEGIS decision brief and technical handover

> **13 December · qualification follow-up.** [Measured results](../../research/experiments/diagnostics/RESULTS.md) leave the PR #16 ratings unchanged. The original decisions below are historical.

> **13 December 2026.** [Real-stack evidence](../../research/experiments/stack/RESULTS.md) supersedes the earlier integration assessment only. Preserve the historical roadmap below. The next proposed decision is independent read-only source qualification followed by consented responder feasibility.

> **Later integration decision.** The [workspace and software rehearsal](../../research/experiments/integration/RESULTS.md) cover the approved bounded portions of 06–08. The adoption and engineering rubrics remain unchanged.

> **Subsequent owner decision, 12 December.** Items 01–05 were approved as a separate [controlled investigation](../CONTROLLED_RELEASE.md). [Results and updated product assessment](../../research/experiments/controlled/RESULTS.md) supersede the proposal status for that slice. The brief below records the earlier decision point.

12 December 2026 · Accepted baseline [PR 12](https://github.com/rajaryan1111/aegis-ai-reliability/pull/12) · Owner review · No roadmap item authorized

## Decision

**Start with one on-call decision.** Checkout became slow after a deployment. Should the responder investigate the release, a shared dependency or a gap in the measurements? A useful answer shows the exposed and unaffected cohorts, the event times and arrival times, the strongest counterexample and one safe next check. It can say that the evidence cannot distinguish the causes.

The initial user is an on-call engineer on a small SaaS team that already has telemetry and deploy history. An engineering lead can evaluate whether a second opinion shortens the time to a **correct** next check without increasing wrong rollback recommendations. There is no customer evidence yet. Do not promise incident savings or start with a replacement observability platform.

**Proposed first investment** is 70–110 engineer hours on an owned three-service application, bounded OpenTelemetry metrics and traces, an arrival-aware ledger, a release comparison and a one-page investigation record. The local spending target is ₹0 in additional services. Stop if the record cannot distinguish a coincidental deployment in controlled cases. A successful demonstration would justify a blinded responder comparison. It would confer no production access.

## Choose the right document

| If you want to… | Read |
|---|---|
| Run it, understand trust boundaries, restore evidence or explain the code | [Technical handover](handover.md) |
| Judge customer need, competitors and how to measure business value | [Market analysis and measurement plan](market.md) |
| See where diagnosis breaks, which datasets are admissible and how to test research claims | [Field conditions and research opportunities](field.md) |
| See the live operator walkthrough, role-specific journeys and hiring evidence | [Experience and hiring review](experience.md) |
| Compare 28 feature decisions, engineering estimates, resources and validation | [Prioritized feature matrix](features.md) |
| Evaluate four architectures, the 11-step demonstration and milestone gates | [Architecture and proposed sequence](roadmap.md) |
| Check severity, dependencies, acceptance criteria and stop conditions | [Limitation register](risks.md) |

The linked reviews cite primary sources inline. Vendor capabilities describe documented scope, not comparative test results. Job pages and pricing can change. Resource ranges and maturity scores are engineering judgments. No human study, customer deployment, independent certification or third-party replication is implied.

## Current state and stabilization

| Status | Capability and boundary |
|---|---|
| Hosted | Protected synthetic replay with Python API, minute selection, historical crossings, service ranking and evidence. No streaming feed, model calls or operational access. The signed-in desktop view was inspected for the product review. The existing responsive and laboratory audit evidence still applies to the unchanged bundle |
| Private accepted | P0–P6 and the approved P7 comparison studies retain their recorded acceptance. The private stack has scoped ingestion, detection, investigation, verification and tightly controlled fixture recovery. The controls do not authorize a live company rollback |
| Experimental | The [locked correction](../../research/experiments/stabilization/README.md) estimates a common early sensor offset using evidence available at decision time. One fresh paired evaluation improved shifted localization, preserved both cascade comparisons and still missed a shifted calibration gate. No further fitting, promotion or changes to the viewer or operational defaults |
| Residual security and durability | The isolated graph comparison still requires an affected serializer. The approved test entry point blocks its use. Two owner-only archives passed restore checks on one machine. Device loss remains a risk. See [records and hashes](../WORKLOG.md) |
| Proposed only | Live sample instrumentation, exposure comparisons, responder evaluation, real integrations, pilots and any change to action authority need separate decisions. These proposals do not amend the phase plan |

## Technical assessment

Keep the owner's established engineering rubric and scores. The paired finding is informative, but the predefined gate failed. The evidence supports no increase. The overall assessment is the existing judgment, not a newly averaged score. The right column lists evidence to reach or sustain 9.5, without guarantees.

| Dimension | Before → current / 10 | Evidence needed |
|---|---|---|
| Architecture | 9.4 → 9.4 | Validate replay, ingestion and effect isolation across a real adapter and a failed worker |
| Code quality | 9.4 → 9.4 | Have another maintainer change an adapter using stable contracts and regression tests without privileged access |
| Technical complexity | 9.4 → 9.4 | Demonstrate correct ordering, late data and bounded recovery under realistic concurrent input |
| AI effectiveness | 7.6 → 7.6 | Beat strong controls on a sealed external population with calibrated subgroup risk, useful coverage and independent replication |
| Security | 9.4 → 9.4 | Resolve or retire the affected dependency with comparison parity, independently review identity, tenant and recovery boundaries |
| Testing and reliability | 9.5 → 9.5 | Maintain current private scope. Add fault and soak gates before widening operating claims |
| Scientific methodology | 9.4 → 9.4 | Independent preregistered replication, adjudicated incident data and blinded responder outcomes |
| Reproducibility | 9.4 → 9.4 | A second party reproduces decisions from frozen inputs and verifies a separate-device restore |
| Innovation | 9.2 → 9.2 | Show incremental operator benefit from time-correct counterevidence and audited outcomes against simpler alternatives |
| Production readiness | 7.4 → 7.4 | Operated pilot, sustained service indicators, on-call ownership, tested access withdrawal, rollback and off-host disaster recovery |
| Portfolio value | 9.5 → 9.5 | Retain honest boundaries and short reproducible examples. Obtain permission before sharing any new case |
| **Overall** | **8.9 → 8.9** | Repeatable field value, independent scrutiny and operational assurance across these dimensions |

## Product maturity

This separate adoption lens does not update engineering scores. Score each dimension by adding four components in order. Capability (0–3) ranges from absent to prototype, complete bounded workflow and field-ready workflow. Evidence (0–3) ranges from assertion to inspection, repeatable internal test and independent field result. User fit (0–2) ranges from unknown to a plausible task and observed adoption. Rollout (0–2) ranges from blocked to controlled delivery and supported repeatable operations. Whole points avoid false precision. A 9.5 target therefore requires all four maxima on this lens.

| Dimension | C + E + U + R | /10 | Current evidence and the missing demonstration |
|---|---|---:|---|
| Real-world usefulness | 1+1+1+0 | 3 | A credible synthetic task. Demonstrate faster correct checks on real, authorized incidents across teams |
| User-friendliness | 2+2+1+1 | 6 | Tested replay controls. Observe first-use success and error recovery across roles and assistive technologies |
| Integration readiness | 1+1+1+0 | 3 | Scoped local inputs. Prove versioned connectors handle revocation, duplicates, missing context and backpressure in use |
| Enterprise adoption | 1+1+0+0 | 2 | Lab controls. Pass a customer's identity, isolation, retention, service and recovery review in operation |
| Business value | 1+0+1+0 | 2 | A testable time-saving mechanism. Establish net benefit after setup, maintenance and false-action costs on repeated cohorts |
| Competitive differentiation | 2+1+1+0 | 4 | Reproducible evidence and separated authority coexist in the lab. Show superior decisions at equal information and cost against the incumbent workflow |
| Developer experience | 2+2+1+1 | 6 | Setup guides and CI. Independent developers install, integrate, debug and upgrade without author assistance |
| Demonstration quality | 2+2+1+1 | 6 | Clear protected replay. A new evaluator can reproduce a live owned failure, reject a misleading change and verify recovery under supervision |
| Maintainability | 2+2+1+1 | 6 | Contracts, tests and locked studies. A second team safely handles dependency changes and recovery across releases |
| Scalability | 1+2+0+0 | 3 | Short local measurements. Validate sustained tenant isolation, queue limits, failover and cost under representative volume with operators |

**Decision pending.** Approve or decline only the owned release investigation proposed above. Keep the protected deployment and private recovery boundaries in place. No new workstream starts from this document alone.
