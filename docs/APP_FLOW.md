# Incident lifecycle

Only the server changes incident state. Every transition records the prior revision, event, actor, UTC time and resulting revision. Invalid transitions reject without an effect. Runs, job leases, decisions and receipts have separate identities. A model's output cannot set an incident state.

| Current state | Guard or event | Next state and visible result |
|---|---|---|
| No incident | Validated detector event and unique dedup key | OPEN with provenance and anomaly window |
| OPEN | Investigation claimed for current revision | INVESTIGATING with stage and deadline |
| INVESTIGATING | Offline profile reaches a supported or abstained diagnostic summary | REPORTED, terminal read-only result with evidence and no action routes |
| INVESTIGATING | Verifier finds material support and fresh live prerequisites | REVIEW with ranked hypotheses, alternative explanation and controls |
| INVESTIGATING | Missing, contradicted, over-budget, denied or provider failure | MANUAL with reason and retained partial findings |
| REVIEW | Investigator submits one allowlisted immutable proposal | AWAITING_APPROVAL with signed-in reviewer view and expiry |
| REVIEW or AWAITING_APPROVAL | Decline, expiry, stale revision or changed evidence | MANUAL, invalidate prior proposal |
| AWAITING_APPROVAL | Independent human approval, current policy and atomic grant consumption | QUEUED with durable dispatch ID |
| QUEUED | Runner confirms generation, scope and expiry | EXECUTING with fenced claim. Invalid precondition → MANUAL |
| EXECUTING | Durable successful receipt | VERIFYING with fresh observer windows |
| EXECUTING | Unknown outcome, timeout or failure | MANUAL with target lock until reconciliation |
| VERIFYING | Sustained healthy signal and guardrails under sufficient fresh traffic | RESOLVED with separate observer verdict and window references |
| VERIFYING | Degraded, missing, insufficient or conflicting signals, verification deadline | MANUAL with unresolved state and recovery playbook |
| MANUAL | Reconciled and authorized reinvestigation or compensating proposal | OPEN for new investigation or REVIEW for a separately reviewed rollback; retain parent linkage |
| RESOLVED | A new regression is detected | Create linked OPEN incident; keep prior history immutable |

**Recovery oracle for the owned fixture.** Pre-register a healthy five-minute baseline and an immediately preceding degraded minute on the customer-facing endpoint. Capture both before approval and require the degradation to persist at dispatch. After the receipt, independently sample three consecutive one-minute windows within five minutes, each with ≥30 synthetic requests, error fraction ≤1%, p95 latency ≤1.2× baseline p95 and no worsening of a designated downstream guard. Require known source timestamps, a healthy baseline, a live workload and fresh target generation. Missing evidence yields inconclusive. These are proposed fixture thresholds. A return to health after an intervention is temporal evidence; attributing causation requires matched no-action runs.

In offline mode stop at the review summary or abstention. Replays show historical actions and a recorded verdict, with the mode label persistent and mutations absent. [Interface](DESIGN.md) · [Policy](SECURITY.md)
