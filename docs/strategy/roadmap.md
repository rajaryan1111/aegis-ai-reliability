# From replay to a controlled investigation

> **13 December · current priority.** [Advanced qualification](../../research/experiments/diagnostics/RESULTS.md) now covers controlled positive release leads and locally administered credential withdrawal. Next seek independently administered read-only validation and operator replication on varied traces. Human participation and distribution require separate clearance. No pilot or recovery expansion.

> **13 December 2026.** [Real-stack evidence](../../research/experiments/stack/RESULTS.md) supersedes the earlier integration assessment only. Preserve the historical roadmap below. The next proposed decision is independent read-only source qualification followed by consented responder feasibility.

> **After PR #14.** The owner approved 06–08 for local read-only integration and the feasible [software rehearsal](../../research/experiments/integration/RESULTS.md). [Remaining priorities](../../research/experiments/integration/RESULTS.md#assessment-and-stop-conditions) require separate decisions. No participant or pilot is implied.

> **Decision recorded.** The [separate owner amendment](../../research/experiments/controlled/README.md) covers only 01–05. The remaining options below are still proposals.

[Decision brief](README.md) · [Feature estimates](features.md) · [Risk register](risks.md)

**Owner decision pending.** These are proposed delivery milestones outside the accepted phase structure. None grants network, customer, model, publication or intervention authority. Do not begin a later milestone because an earlier one works.

## 13 December 2026 · current decision

The original proposals below are historical. Read the [replication results](../../research/experiments/replication/RESULTS.md)
before considering another milestone. The reader kit and protected recorded
review are implemented. Next priorities for separate approval are to measure
unobserved queue and shared waits, validate weak-signal and abstention rules
on fresh cases, then obtain independent source administration and a consenting
18-engineer evaluation. Keep recovery on hold while strong unsupported leads
remain. No change to the approved recovery boundary.

## Five changes worth doing first

In implementation order, build one owned three-service workload, export real bounded telemetry, preserve arrival-time evidence, attach release exposure, and show a decision packet with an explicit unknown state. These are interdependent. Without the workload the evidence stays synthetic. Without arrival times the comparison may see the future. Without a counterexample an unrelated deploy can appear causal. Without an operator task none of this demonstrates practical value.

**First decision to test:** Can a responder distinguish an actual release-linked regression from an unrelated deployment more reliably and quickly than with an existing chart plus a change log?

### Example case design

Use a local gateway, checkout service and inventory dependency. Send generated requests with opaque, short-lived IDs. Begin with a quiet interval. Compare an unchanged cohort with a new revision under matched offered load. In a separate control, change the release marker while only the shared dependency slows. Include a healthy release, retry burst, absent release record, lost exporter and clock skew. Keep the scenario controller's ground truth inaccessible to the reader and sealed before scoring.

A proposed first screen might say “Checkout latency rose after the rollout. Both versions slowed. The deployment alone does not explain that pattern. Compare inventory span duration for both versions.” Every statement links to a bounded query or event. If coverage is inadequate, identify the missing signal and withhold a causal recommendation. This example is illustrative.

## Architecture choices

The [current system](../ARCHITECTURE.md) has private PostgreSQL and versioned Parquet, a read-only investigative path, a separately authorized fixture recovery path, and an independently deployed seven-file synthetic replay. Keep those boundaries. The diagram below describes a proposal only.

```mermaid
flowchart TD
    T[Owned app telemetry] --> C[Local allowlist and limits]
    D[Revision events] --> C
    C --> V[Validated events with two clocks]
    V --> P[Immutable evidence chunks]
    V --> Q[PostgreSQL jobs and policy]
    P --> W[Bounded investigator]
    Q --> W
    W --> E[Evidence packet]
    E --> H{Human decision}
    H -->|Withhold| A[Audit and review]
    H -->|Explicit scoped grant| X[Isolated fixture runner]
    X --> R[Durable receipt]
    T --> O[Independent observer]
    R --> A
    O --> A
```

| Environment | Ingestion, data and computation | Identity, resilience and limits | Planning resources and incremental cost |
|---|---|---|---|
| Local development now | Native registered imports, PostgreSQL job state, immutable Parquet, deterministic ranking. Offline research serially | Loopback and scoped lab roles. Preserve original evidence and credentials. One failure domain | Existing M3, 8 GB unified memory, reserve ≥10 GiB free. ₹0 service spend using installed tools |
| Controlled demonstration | Three native app processes, one local collector exporting allowlisted metrics and sampled spans, file-backed bounded batches and release manifest. Single worker with backpressure. Optional inference off | Trust only local sources. Reject oversized batches, cap series and stop on disk pressure. Distinct observer, no public ports or production credentials | Target 2–4 cores and ≤3 GiB incremental service RSS, ≤2 GiB evidence plus reserve. Close other heavy workloads. ₹0 with existing hardware, subject to measured fit |
| Small-company pilot | One team and service group. Pull bounded source windows or receive signed events. Keep raw data in customer systems. Store redacted evidence chunks and job leases locally to tenant. One API and worker pool | Organization login, role revocation, export restrictions, quotas, retention, alert delivery, separate encrypted backups and tested restore. No remediation rights | Trial estimate 2–4 vCPU, 4–8 GiB RAM and 20–80 GiB disk plus separate backup. Existing approved capacity could avoid new charges. Hosting, labor, retention and provider API costs unknown |
| Larger production | Partition by tenant and time, scale stateless ingress and leased workers independently. Dedicated queue only after measured lag or DB contention. Governed object store and managed or replicated database. Model serving isolated behind quotas | Regional residency, separated keys, identity lifecycle, least privilege, independent audit custody, failover, recovery exercises and staffed on-call | Starting load-test hypothesis of two 4-vCPU/8 GiB application nodes plus database, storage, monitoring and redundancy. Size by measurement and obtain quotes. No zero-cost assumption |

### Decisions to delay until evidence warrants them

- **Streaming.** Begin with 5–15 second bounded micro-batches. Preserve event time, original arrival, source and revision. Use source-scoped idempotency keys, reject conflicting duplicates, mark late revisions and expose backlog age. Move to a durable event broker only if the declared freshness target fails after tuning measured bottlenecks.
- **Storage.** Keep searchable control metadata in PostgreSQL and immutable samples by digest in restricted storage. Keep customer log bodies, credentials and model inputs out. Estimate uncompressed volume as events/s × average retained bytes × 86,400 × days. At a hypothetical 10 events/s and 400 bytes each, one day is 345.6 MB before indexes, replicas or backups. A 15-minute demo would retain about 3.6 MB at that rate. Measure actual cardinality and reject excess with explicit drop counts.
- **Models.** Keep the statistical baseline. Use bounded workers for optional local inference only where a blinded comparison beats the template at equal evidence. Set deadlines and reject unsupported claims. Never give an inference process execution credentials. Preserve deterministic replay if inference times out.
- **Operations.** Record ingestion lag, rejected material, missing fractions, job age, coverage, evidence latency and denied effects. Use a separate monitor and an independently accessible restore copy before any pilot. Recovery exercises need role reconstruction, partitions, checkpoints, keys and observer continuity. Define RTO and RPO with the customer first.
- **Integrations.** Standardize [service identity](https://opentelemetry.io/docs/specs/semconv/resource/service/) and [deployment environment](https://opentelemetry.io/docs/specs/semconv/resource/deployment-environment/). Begin with a signed local revision file. Later select one of [GitHub deployment status](https://docs.github.com/en/webhooks/webhook-events-and-payloads) or [GitLab events](https://docs.gitlab.com/user/project/integrations/webhook_events/). Keep API credentials local and scoped. Preserve the existing incident manager as the routing authority.

## Proposed milestones and stopping rules

| Milestone | Scope in sequence | Hours | Resources, gate and expected value |
|---|---|---:|---|
| **Owned release investigation** | 01 → 02 → 03 → 04 → 05 | **70–110** | M3 local, ₹0 service target. Require a clean start and stop, a redacted event stream, a matched control and a reproducible explanation. Demonstrates real telemetry and a useful next check |
| **Responder comparison** | 06, one 07 provider and 08 | 44–78 | Mocks fit locally. Live sources and human participants need approval. Require blinded tasks and prespecified uncertainty before any time-saving claim. Stop if checklist performance matches the product |
| **Evidence quality** | 14 then 10, using fresh data after comparison | 42–80 | Local bounded research. Require trustworthy spans, graph perturbation tests and shift-aware selective calibration. Independent validation remains external. If gains disappear, retain simple ranking |
| **Recovery rehearsal** | 09 after an approved local action amendment | 26–46 | Owned isolated target only, existing private controls and a real human approver. Require rejection, lost acknowledgement, observer failure and restoration evidence. No general command interface |
| **Single-team read-only pilot** | 11 → 12 → 13 after value and data-governance gates | 92–172 | Separate approved host, identity provider, steward, backup destination and operations owner. Require end-to-end isolation, deletion, agreed SLOs, off-host restore and operator acceptance. Cost unquoted |

First two milestones total 114–188 engineering hours if both are approved. Calendar time depends on access, iteration and recruitment. Subsequent features from the [matrix](features.md) compete for priority after feedback. Enterprise expansion has no authorized budget.

### Proposed first milestone acceptance

1. A clean installation on the target Mac starts and stops twice without external credentials or state loss. Record peak memory, dropped observations and time to first healthy signal. Abort above the agreed memory or disk budget.
2. Use an isolated, explicitly approved lab with at least two repeats per condition. Predeclare healthy, revision regression, unrelated deployment, downstream slowdown, missing measurements and out-of-order delivery. Do not invoke real service faults.
3. Every retained observation resolves to a source, time, revision and scoped digest. Duplicate delivery is idempotent. A future arrival changes only a subsequent revision. No secret canary reaches a stored packet, UI or log.
4. The packet identifies the affected cohort when demonstrable, exposes counterevidence for the unrelated release and withholds a causal statement when measurements are insufficient. Compare against a chart and last-deploy heuristic. Report misses. This small acceptance exercise does not support accuracy or business claims.
5. No customer integration, write grant, field ROI or external publication. Collect a clean shutdown and offline replay receipt before proposing the human comparison.

## Eventual end-to-end demonstration

| Step | Visible proof | Boundary |
|---|---|---|
| 1. Start | Owned services and synthetic requests, version labels and an independent healthy control | Local only |
| 2. Introduce an authorized condition | Predeclared reversible lab setting or benign revision with known extra latency, timer and stop switch | Explicit fixture approval, never a shared cluster |
| 3. Receive | Actual spans, request counts and revision events from the running application | No request body or PII |
| 4. Detect | Timestamped threshold crossing and first available evidence | Do not confuse detection with localization |
| 5. Investigate | Compare exposed and unexposed requests and dependency timing | All reads bounded to the case |
| 6. Rank | Show candidate, alternative, current support and missingness | No fabricated probability |
| 7. Explain | Replay supporting links and demonstrate a control where the answer is unknown | Template first |
| 8. Recommend | Show exact rollback diff, scope, expected outcome, expiry and disqualifying conditions | Recovery milestone only |
| 9. Authorize | Separate human verifies and accepts or rejects the precise proposal | Rejection must cause zero changes |
| 10. Execute and verify | Isolated runner records one receipt. Independent observer checks healthy windows and load. With failure, stop and obtain separately authorized rollback | No self-approval or retry of an uncertain effect |
| 11. Record | Verify the audit chain and show original evidence, revision, human decision, receipt and observed outcome | Export only reviewed, authorized material |

Steps 1–7 are the proposed read-only demonstration. The current project already has separate local recovery mechanisms. Joining them safely into this new running example needs explicit approval. No fault injection was performed for this review.
