# AEGIS release guide

AEGIS helps an on-call engineer decide whether a rollout or a dependency
better explains a change in service behavior. A graph or timestamp can
suggest where to look. The investigator compares exposed and unexposed
requests, checks for contradictions and records what could change the
decision. A separate governed lab tests how to verify an intervention.

## Two minutes for a reviewer

Use the [protected recording](PROTECTED_REPLAY.md) with existing project
access. In A, open E2 and compare checkout v1 with v2. Follow E3 to test
the inventory explanation. Type **Did v2 cause this?** and inspect the
limitations. Switch to B to see a failure shared across revisions. In C
explain why missing data prevents the same conclusion. Export the draft.
Keep impact, cause and authorization unresolved unless independently
verified. D provides a healthy comparison. The synthetic replay is separate.

## Local lab and technical walkthrough

Use a private checkout with uv and Python 3.12. From the repository root run

```sh
uv run --locked --no-dev --group live python -m aegis.live demo
```

Follow the local prompt in a private browser. This generates actual local
requests with simulated provider endpoints. Verify source and collection
time, select a decision, inspect the service path and compare revisions.
Search for inventory. Open a second scoped record and compare its observed
differences before exporting. Inspect the evidence the answer cites. Lock
the session when finished and stop the foreground process. Follow
[lab setup and shutdown](STACK.md) for official monitoring and
[source configuration](INTEGRATION.md) for operator-owned snapshots.
Credentials stay with the reader. A successful connection does not establish
freshness, complete traces or a cause.

```mermaid
flowchart TD
  L[Lab requests and OTel spans] --> I[Scoped evidence and cutoffs]
  P[Approved Prometheus and GitHub reads] --> I
  I --> D[Statistics and revision comparison]
  D --> A[Signed local decisions]
  A --> U[Local investigation and export]
  U --> G[Grafana link]
  R[Published aggregates and synthetic examples] --> H[Protected Python replay and browser]
  T[Separate enrolled lab observations] --> B[Policy and exact human proposal]
  B --> X[Bounded target and durable receipt]
  X --> O[Observer windows and audit]
  O --> M[Resolved or manual review]
```

## Code and evidence map

- `aegis/live` contains collection, archive and browser code. See
  [architecture](ARCHITECTURE.md), [contracts](API_CONTRACTS.md),
  [access control](ACCESS_CONTROL.md) and [threat model](THREAT_MODEL.md).
- `research/experiments` contains the [controlled lab](CONTROLLED_RELEASE.md),
  [monitoring evidence](../research/experiments/stack/RESULTS.md),
  [diagnostic comparisons](../research/experiments/diagnostics/RESULTS.md),
  [wait study](../research/experiments/completion/RESULTS.md) and
  [replication commands](../research/experiments/completion/README.md).
  Statistical baselines, exposure comparison and deterministic questions
  carry the walkthrough. See [model scope](MODEL_PLAN.md). Qualitative
  evidence strength is not a calibrated probability.
- `research/experiments/p5/ui` supplies the isolated viewer. Only its
  [allowlisted deployment bundle](PROTECTED_REPLAY.md) may be uploaded.
  No local database, model, signer, live ingestion or executor is hosted.
- `research/experiments/p4` holds the [separate lab](../research/experiments/p4/README.md).
  Check target, generation, digest, impact, expiry and the independent
  observation plan in a trusted terminal. A person must review and sign
  the precise proposal. On uncertainty resume observation. Never infer
  success from dispatch or retry an uncertain action. Compensation needs
  its own review. Persistent symptoms stay manual.
- `tests`, `model_tests`, `scripts` and `.github/workflows` contain
  release gates. Reproduce [participant contracts](../research/experiments/responders/README.md)
  separately from [recruitment](../research/experiments/responders/RECRUITMENT.md).
  Use the [reader kit](READER_QUALIFICATION.md) and [pilot checklist](PILOT_READINESS.md)
  only with explicit administrator permission.

## Operations and review findings

| Symptom | Safe check |
|---|---|
| Login redirect or denial | Use project access and the protected deployment host. Do not share tokens or disable protection. |
| Health passes but readiness fails | Check request ID and sanitized function logs. Confirm the seven source hashes. Retain or restore the known good deployment. |
| Stale or absent source | Check authorized endpoint, scope, clock and a new scrape after restart. Preserve the empty cut. Do not widen credentials or retry indefinitely. |
| Incomplete evidence | Record missing spans and waits. Compare request mix before assigning a rollout cause. |
| Suspect receipt or partial action | Stop dispatch, retain audit, check the target and separate observer. Escalate unresolved state. |
| Restore | Reopen a private copy with its matching keys under the same access restrictions. Verify the signed plan, receipt and file hashes before use. Reject mismatches. |

The final changes preserve API and persistence contracts. No schema
migration is required. The study runs separately from serving. The
browser selects cited answers from bounded evidence. The question field
has no command channel. Secrets, raw evidence, journals and keys must stay
out of version control and logs. Keep private research evidence for at
most 30 days under the [data policy](DATA_POLICY.md). A verified local
reopen does not cover device loss. Preserve the previous deployment for
[rollback](PROTECTED_REPLAY.md) and repeat authenticated and anonymous
checks after any change. Retain the optional graph quarantine.

## Interview and handoff

- Résumé example — Built an evidence-linked incident workspace using
  OpenTelemetry, Prometheus and GitHub metadata with scoped local replay.
- Résumé example — Evaluated paired diagnostic decisions across five
  controlled service graphs. Measured 48/50 eligible leads and documented
  two queue misses in an offline experiment.
- Discuss why a first-place service can be a waiter, how a deployment
  timestamp can mislead, and why even a genuine execution receipt cannot
  prove service recovery.

First seek independent replication and authorized monitoring administration.
The blinded study needs 18 consenting engineers. A new native trial requires
a real approver. Keep queue discrimination and probability calibration
open. Optional backlog includes configured SLO context and ownership
metadata once authoritative objectives and service records exist. There
is no customer rollout or independent productivity claim.
