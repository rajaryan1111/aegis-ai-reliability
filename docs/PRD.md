# Product requirements

**User problem.** An operator must decide which service to inspect, which evidence supports that choice and whether an approved corrective action restored service. An ML reviewer must be able to reproduce the ranking without seeing the hidden fault label. An integration engineer needs a repeatable way to onboard telemetry. These are target users; no customer engagement or demand measurement is claimed.

**MVP.** Import a governed case, detect an incident, rank candidate services, retrieve supporting passages, investigate using bounded tools, verify or abstain, request a human decision, change one synthetic target in an isolated live sandbox and independently observe recovery. The review UI and comparative evaluation are part of delivery. Offline diagnostic evaluation and live recovery have separate evidence and acceptance gates.

**User stories.** An operator opens a timeline and follows a candidate to its timestamped evidence; a reviewer rejects an unsupported causal assertion; an approver sees exact changes and may decline; a researcher replays identical held-out inputs; an integrator validates a new source before any model sees it.

| ID | Mandatory behavior | Acceptance |
|---|---|---|
| R01 | Ingest a licensed case with immutable provenance | T01 |
| R02 | Validate telemetry and isolate gold labels | T02 |
| R03 | Detect and open a single incident | T03 |
| R04 | Train and compare classical and neural baselines | T04 |
| R05 | Rank causes with inspectable supporting signals | T05 |
| R06 | Retrieve tenant-authorized versioned evidence | T06 |
| R07 | Run a bounded and resumable investigation | T07 |
| R08 | Verify support, freshness and uncertainty | T08 |
| R09 | Authenticate and enforce role/resource boundaries | T09 |
| R10 | Bind human consent to a single sandbox action | T10 |
| R11 | Execute one reversible action under confinement | T11 |
| R12 | Independently verify recovery and handle ambiguous effects | T12 |
| R13 | Expose investigation and approval history accessibly | T13 |
| R14 | Record auditable transitions, telemetry and budgets | T14 |
| R15 | Track, promote and roll back tested models | T15 |
| R16 | Evaluate end to end and distinguish replay from live | T16 |
| R17 | Bound deployment resources and recovery | T17 |
| R18 | Minimize data, redact egress and enforce retention | T18 |

Success requires reproducible input hashes and measured outcomes, zero unauthorized effects/disclosures in the named suite, one live independently observed recovery, one unrecovered or inconclusive example, and honest seven-arm evaluation. Performance uplift is a hypothesis. Accept a well-supported negative result. Advanced extensions include temporal/graph ablations, local model comparisons and cluster integration. Enterprise availability SLAs, unattended changes to real services, payments, live public credentials and a commercial SaaS launch are outside the MVP.

[Acceptance tests](TEST_PLAN.md) · [Scientific measures](EVALUATION_PLAN.md) · [Traceability](REQUIREMENTS_TRACEABILITY.md)
