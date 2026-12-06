# Pre-implementation audit

**CONDITIONALLY READY** for the native, read-only P1 foundation after separate implementation authorization. The evidence supports defining and testing the first local adapter and scoped store. Docker resource use, live isolation, real recovery, final benchmarking and product demand remain open gates. No production deployment or integrated application result is claimed.

## Review results

An independent read-only reviewer examined the architecture, product flow, data, model, SRE, security and lifecycle contracts against the measured evidence. The author reconciled cross-document findings and verified file references and requirement/test mappings. This is a design and artifact review. The following fixes define acceptance criteria; the product will need to pass them after implementation.

| Severity | Finding | Resolution and product test |
|---|---|---|
| High | Detector trigger and diagnosis cutoff were conflated, permitting future observations | Separate the trigger from a frozen later decision cutoff and filter event and arrival times for all arms and tools. T02/T08. |
| High | A supported offline investigation could not reach a legal endpoint | Add terminal REPORTED for replay diagnosis; allow no proposal or dispatch from this state. T08/T16. |
| High | Reconciliation lacked an authorized role and rollback argument bounds | Assign a reconciliation officer, require independently verifiable evidence, bind a separate restore proposal to the durable parent receipt and prior value. T09–T12. |
| High | Target changes and durable receipts could diverge on crash | Require target-local atomic state, generation, dispatch key/digest and receipt, identical-key deduplication and a conflict on changed payload. T11. |
| Medium | Different rules grouped repeated incidents | Canonical split connects repetitions of a service/fault family within system/suite, overlapping windows and alternative views. Purge spanning groups; three profiled cases stay in development. T02/T04. |
| Medium | Schema test could reject genuine constant channels | Retain observed constants and zeros with masks; quarantine ambiguous required evidence and invalid timestamps. T02. |
| Medium | Repeated releases could select on final test results | Select using development data and require fresh sealed groups for new confirmatory claims about changed candidates. T04/T15. |

A second independent review covered the completed roadmap, deployment, integration, portfolio and budget documents. It identified overlapping read/job retries and an ambiguous P1 write prohibition. The contracts now persist one retry per logical read across job redeliveries and permit local ingestion writes while disabling remediation. The budget also includes estimates at the canonical agent limit.

Two further High findings concerned unknown historical arrival times and the rollback request shape. The evaluation and schema contracts now distinguish measured arrival from simulated/event-time replay. The proposal API now requires a scoped parent receipt for compensation, derives the prior value server-side and rejects overrides. Tests T02/T08/T10/T12 cover these boundaries.

## Scope-specific release gates

| Gate | Evidence / disposition |
|---|---|
| Research coverage and provenance | Ten byte-preserved inputs, 236 registry IDs screened; see detailed semantic coverage and remaining lower-priority claims. [Research matrix](../research/verification/CLAIMS_MATRIX.md) |
| Research scientist / ML | Unequal suite sizes, correlated groups, prior/name controls, oracle-onset analysis, judge calibration and uncertainty are accounted for. Corpus-wide quality and achievable power remain open until admission. |
| Architect / MLOps | Separate data/operations planes, pinned probes, bounded graph, immutable releases and target idempotency specified. Clean integrated lock, PostgreSQL checkpointer and restore drill remain P1–P5 tests. |
| Security / SRE | Human consent, least privilege, replay protection and observer thresholds specified. End-to-end denial, egress, fresh health verification and full profile resources still require a running fixture. |
| Product / FDE | One owned fault and operator workflow, restricted onboarding, explicit acceptance and unresolved human demand. No commercial benefit estimate. |
| Technical interviewer | Evidence distinguishes a trained baseline, sampled failures, prior work and a proposed application. Public portfolio metrics require a frozen release report. |

**Next milestone.** After explicit authorization, implement P1 with one owned fixture, idempotent reimport, immutable manifest, strict schema, sealed truth and two-tenant denial tests. Keep target mutations and paid inference disabled. Local case, queue, audit and manifest writes are required for P1. Escalate to live demonstration only after the independent host, security and observer gates pass. [Roadmap](PHASES.md) · [Tests](TEST_PLAN.md)
