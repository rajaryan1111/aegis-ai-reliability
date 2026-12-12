# Feature decisions and scoring

[Decision brief](README.md) · [Milestones](roadmap.md)

These are owner-review options. No new product feature has been implemented or approved. Scores compare proposals, independently of the existing engineering rubric. Each factor ranges from 1 (weak, risky or blocked) to 5 (strong, safe or ready). Estimates are engineering judgments without customer validation.

- **Practical value** out of 100 = 6 × responder utility + 5 × business relevance + 4 × differentiation + 2 × recruiter relevance + 3 × scientific learning.
- **Feasibility** out of 100 = 5 × effort fit + 4 × hardware fit + 4 × security manageability + 3 × maintenance fit + 2 × cost fit + 2 × dependency readiness. Upper estimated hours up to 16, 28, 48, 90 and above 90 map to effort scores 5 through 1. The factors below appear in these orders.
- **Priority** uses dependency and release gates first. Critical items form the smallest testable workflow. High items establish benefit, differentiation or pilot safety. Medium items respond to confirmed workflow gaps. Optional items require specific evidence. Reject duplication and unsafe autonomy regardless of numerical rank. A high score does not authorize work.

Planning envelopes below are incremental bounds for a short local test, excluding OS, browser and existing PostgreSQL. They are estimates to validate, not measured minimums. Reuse processes and run memory-heavy components serially.

| Profile | CPU and working RAM | Extra disk | Hosting and free feasibility |
|---|---|---|---|
| S | ≤1 core, 128–384 MiB | 50–500 MiB | Native process or current UI. No new paid service for local mocks. Real integrations require authorization and existing entitlements |
| L | 1–2 cores, 256–700 MiB | ≤1 GiB | Loopback sample services. Feasible locally for ₹0 incremental service cost |
| M | 1–2 cores, 0.5–1.5 GiB | 1–3 GiB | Bounded local jobs with memory checks. No concurrent inference. A full container stack may need another machine |
| P | 2–4 vCPU, 4–8 GiB | 20–80 GiB | Dedicated pilot or separate host. Free only with authorized spare capacity and existing services |
| X | 4–8+ cores, 8–32+ GiB | 50–500+ GiB | Research or platform capacity. No free deployment assumption. Existing small model can be probed locally in isolation |

| ID | Option | Priority | Value | Feasibility | Engineer hours | Profile | Needs |
|---|---|---|---:|---:|---:|---|---|
| 01 | Three-service local starter and preflight | Critical | 87 | 91 | 12-18 | L | none |
| 02 | OTel metrics and sampled trace export | Critical | 100 | 78 | 18-28 | M | 01 |
| 03 | Arrival-aware evidence ledger | Critical | 100 | 82 | 14-22 | S | 02 |
| 04 | Release and exposure timeline | Critical | 97 | 89 | 10-16 | S | 02,03 |
| 05 | One-page evidence packet and guided replay | Critical | 97 | 84 | 16-26 | S | 03,04 |
| 06 | Prometheus range and Grafana evidence links | High | 84 | 75 | 12-22 | S | 03,05 |
| 07 | GitHub or GitLab change adapter | High | 84 | 74 | 14-24 | S | 04 |
| 08 | Decision comparison with responders | High | 98 | 71 | 18-32 | S | 05, consent |
| 09 | Independent local recovery rehearsal | High | 100 | 62 | 26-46 | M | 05, new authorization |
| 10 | Release-aware drift and abstention study | High | 89 | 71 | 20-40 | M | 03,08, fresh protocol |
| 11 | Scoped identity, retention and deletion | High | 88 | 47 | 46-86 | P | 05, approved identity provider |
| 12 | Observer and restore service | High | 88 | 45 | 28-52 | P | 11, separate infrastructure |
| 13 | Alertmanager or incident-tool intake | High | 84 | 62 | 18-34 | S | 06,11 |
| 14 | Trace map with edge freshness | High | 90 | 71 | 22-40 | M | 02,03 |
| 15 | SLI, error budget and severity context | Medium | 76 | 78 | 14-28 | S | 06, owner definitions |
| 16 | Structured log and database evidence | Medium | 82 | 58 | 24-46 | M | 03,11 |
| 17 | Reviewed historical search and corrections | Medium | 83 | 62 | 22-42 | M | 05,11, steward |
| 18 | Evidence-linked incident summary | Medium | 73 | 79 | 12-24 | S | 05,17 |
| 19 | Read-only Kubernetes, Docker and cloud context | Medium | 81 | 47 | 34-70 | P | 11,14, authorized sandbox |
| 20 | Slack or Teams deep links and ownership | Medium | 64 | 62 | 16-32 | S | 11,13 |
| 21 | Constrained investigation assistant | Optional | 74 | 42 | 30-64 | X | 08,17, independent study |
| 22 | Compose or self-host install profile | Optional | 59 | 60 | 18-34 | M | 01, pilot hardware |
| 23 | Change-point detector comparison | Optional | 68 | 80 | 14-26 | S | 03, labelled time series |
| 24 | Ambiguous multi-fault candidate sets | Optional | 79 | 56 | 26-52 | M | 10,14, adjudicated labels |
| 25 | General telemetry warehouse and replacement dashboards | Not recommended | 28 | 20 | 400-900 | X | Enterprise infrastructure |
| 26 | Autonomous command execution or generated runbooks applied directly | Not recommended | 22 | 20 | 200-500 | X | New governance, safety case |
| 27 | Incident prediction and continuous training on unreviewed tickets | Not recommended | 37 | 20 | 160-360 | X | Real longitudinal cohort |
| 28 | Public multitenant SaaS, SDK suite and universal chat query | Not recommended | 28 | 20 | 500-1200 | X | Commercial and release approvals |

## Scope of each estimate

The estimate includes implementation, focused tests and documentation for the named slice. External review time, platform procurement and continuously operating a service are excluded. Rejected items have rough order-of-magnitude bounds only.

### 01 · Three-service local starter and preflight

**Developer and recruiter** — New contributor cannot run a realistic case. Intended benefit — repeatable setup and teardown.<br>
**Today** — Manual lab exists. **Proposed change** — Native loopback services, bounded driver and dependency checks.<br>
**Risk controls** — Owned traffic only, refuse nonlocal targets. **Test** — Clean install twice, fail safely on occupied port, no leftover process.<br>
**Value factors** 4 / 5 / 4 / 5 / 4 · **Feasibility factors** 4 / 5 / 4 / 5 / 5 / 5

### 02 · OTel metrics and sampled trace export

**Platform and SRE** — No operational input from running code. Intended benefit — observe actual latency and errors.<br>
**Today** — Registered offline intake. **Proposed change** — Allowlisted local collector export adapter with service, route template, version and counters.<br>
**Risk controls** — Drop raw paths, bodies, tokens and IDs before storage. **Test** — Source count reconciliation, exporter outage, redaction and unit checks.<br>
**Value factors** 5 / 5 / 5 / 5 / 5 · **Feasibility factors** 4 / 4 / 3 / 4 / 5 / 4

### 03 · Arrival-aware evidence ledger

**On-call engineer** — Late evidence rewrites past decisions. Intended benefit — reconstruct the original decision.<br>
**Today** — Static windows and experimental arrival ranker. **Proposed change** — Append immutable revisions, event and ingest clocks, sequence, missingness and watermarks.<br>
**Risk controls** — Tenant-scoped source digests and TTL. **Test** — Duplicate, skew, restart, late ordering and no future reads.<br>
**Value factors** 5 / 5 / 5 / 5 / 5 · **Feasibility factors** 4 / 4 / 4 / 4 / 5 / 4

### 04 · Release and exposure timeline

**DevOps and SRE** — Recent deploy is blamed without exposure data. Intended benefit — rule out unrelated releases faster.<br>
**Today** — No deployment inputs. **Proposed change** — Local signed revision events, exposure intervals, cohort comparison and config changes.<br>
**Risk controls** — No repository contents or write tokens. **Test** — Matched and unrelated releases, partial rollout and clock skew.<br>
**Value factors** 5 / 5 / 5 / 5 / 4 · **Feasibility factors** 5 / 5 / 4 / 4 / 5 / 3

### 05 · One-page evidence packet and guided replay

**On-call and junior developer** — Responder cannot tell what to check next. Intended benefit — faster defensible handoff.<br>
**Today** — Replay plus separate operator projections. **Proposed change** — Read-only timeline, cited observations, alternative, unknowns, next check and simple text export.<br>
**Risk controls** — Scope all links and redact exports. **Test** — Blind first-check tasks, keyboard, mobile, contradictory signals, no recommendation on gaps.<br>
**Value factors** 5 / 5 / 5 / 5 / 4 · **Feasibility factors** 4 / 5 / 4 / 4 / 5 / 3

### 06 · Prometheus range and Grafana evidence links

**SRE** — Teams cannot reuse existing charts. Intended benefit — reduce duplicate collection.<br>
**Today** — No supported adapter. **Proposed change** — Read bounded recording rules and link exact UTC graph range.<br>
**Risk controls** — Allowlisted host, scoped query templates, no arbitrary PromQL. **Test** — Stale samples, counter reset, units, source timeout and denied org.<br>
**Value factors** 5 / 5 / 3 / 4 / 3 · **Feasibility factors** 4 / 4 / 4 / 3 / 4 / 3

### 07 · GitHub or GitLab change adapter

**Release engineer** — Manual release records become stale. Intended benefit — automated revision context.<br>
**Today** — Local markers proposed. **Proposed change** — One provider first, validated deployment event inbox and dedupe.<br>
**Risk controls** — Verify signatures or tokens, reject replay, read-only scopes. **Test** — Redelivery, rollback, wrong environment and edited tag.<br>
**Value factors** 5 / 5 / 3 / 4 / 3 · **Feasibility factors** 4 / 4 / 3 / 4 / 4 / 3

### 08 · Decision comparison with responders

**SRE lead** — Unknown benefit versus existing stack. Intended benefit — measure time and harm.<br>
**Today** — Software checks only. **Proposed change** — Counterbalanced evaluation exports and adjudication rubric.<br>
**Risk controls** — Voluntary participation and pseudonymous tasks. **Test** — Preregister baseline, include timeouts, report uncertainty and corrections.<br>
**Value factors** 5 / 5 / 5 / 4 / 5 · **Feasibility factors** 3 / 5 / 3 / 4 / 4 / 2

### 09 · Independent local recovery rehearsal

**Service owner and security** — An action can report success with continuing user harm. Intended benefit — demonstrate governed restoration.<br>
**Today** — Private bounded approval and recovery fixtures. **Proposed change** — Map one allowlisted reversible lab change to dry run, exact diff, blast radius, observer and receipt.<br>
**Risk controls** — Distinct roles, nonce, expiry and separate rollback scope. **Test** — Reject stale grant, lost ACK, duplicate, wrong target, observer outage and failed rollback.<br>
**Value factors** 5 / 5 / 5 / 5 / 5 · **Feasibility factors** 3 / 4 / 2 / 3 / 5 / 2

### 10 · Release-aware drift and abstention study

**Applied ML and SRE** — Drift resembles multiple faults. Intended benefit — reduce harmful certainty.<br>
**Today** — Private trials failed shift gate. **Proposed change** — Reference validity checks, calibrated candidates, selective risk by shift and visible abstention.<br>
**Risk controls** — Separate evaluator labels from ranker. **Test** — Untouched systems, broad incidents, coverage, ECE and risk intervals.<br>
**Value factors** 4 / 4 / 5 / 5 / 5 · **Feasibility factors** 3 / 4 / 4 / 4 / 4 / 2

### 11 · Scoped identity, retention and deletion

**Platform and security** — Organizations cannot safely grant access. Intended benefit — bound data exposure.<br>
**Today** — Local DB roles and Vercel gate. **Proposed change** — OIDC, team/project scopes, role expiry, audit, quotas, deletion jobs and restore controls.<br>
**Risk controls** — Least privilege, per-project keys, purpose and deletion evidence. **Test** — Tenant A/B adversarial tests, offboarding, expired sessions and backup expiry.<br>
**Value factors** 5 / 5 / 4 / 4 / 3 · **Feasibility factors** 2 / 3 / 2 / 3 / 2 / 2

### 12 · Observer and restore service

**Operations lead** — Local tests do not provide lasting protection. Intended benefit — find gaps before an incident.<br>
**Today** — Log monitor and same-host backups. **Proposed change** — Independent probes, protected backups, rotation and paging bridge.<br>
**Risk controls** — Independent secret custody, offsite encryption and egress review. **Test** — Full host-loss drill, signed anchor, restore time and measured data loss.<br>
**Value factors** 5 / 5 / 4 / 4 / 3 · **Feasibility factors** 2 / 3 / 2 / 3 / 2 / 1

### 13 · Alertmanager or incident-tool intake

**On-call** — Separate alerts fragment a case. Intended benefit — reuse existing event groups.<br>
**Today** — One synthetic breach per episode. **Proposed change** — Signed webhook, dedupe window, preserve original IDs, link PagerDuty or incident timeline.<br>
**Risk controls** — Scoped webhook keys and replay guard. **Test** — Duplicates, late resolution, two independent faults, zero suppressed pages.<br>
**Value factors** 5 / 5 / 3 / 4 / 3 · **Feasibility factors** 3 / 4 / 3 / 3 / 3 / 2

### 14 · Trace map with edge freshness

**Platform engineer** — Dependency order is uncertain. Intended benefit — show upstream alternatives.<br>
**Today** — Graphs supplied offline. **Proposed change** — Build versioned service edges from sampled span pairs and expose missing links.<br>
**Risk controls** — Strip payload and baggage, cap cardinality. **Test** — Known graph precision and recall, retries, missing and reversed edges.<br>
**Value factors** 4 / 5 / 4 / 5 / 5 · **Feasibility factors** 3 / 4 / 3 / 4 / 5 / 3

### 15 · SLI, error budget and severity context

**Incident commander** — All threshold crossings appear equally urgent. Intended benefit — prioritize user impact.<br>
**Today** — Raw replay metrics. **Proposed change** — Request-based bad-event fractions, severity policy and links to existing SLO system.<br>
**Risk controls** — Approve denominator and owner visibility. **Test** — Low traffic, partial errors, missing periods, compare existing dashboard.<br>
**Value factors** 4 / 5 / 3 / 3 / 3 · **Feasibility factors** 4 / 4 / 4 / 4 / 4 / 3

### 16 · Structured log and database evidence

**Backend and DBA** — Metrics do not identify query or exception class. Intended benefit — discriminate waits from application faults.<br>
**Today** — No general log connection. **Proposed change** — Template codes, safe fingerprints, pool and wait counters only.<br>
**Risk controls** — No SQL, customer text, bodies or secrets. **Test** — PII canaries, injection text, dropped batches and known stalls.<br>
**Value factors** 4 / 5 / 4 / 4 / 3 · **Feasibility factors** 3 / 4 / 2 / 3 / 3 / 2

### 17 · Reviewed historical search and corrections

**Junior developer and service owner** — Stale advice circulates across shifts. Intended benefit — find current verified procedures.<br>
**Today** — Private scoped retrieval. **Proposed change** — Versioned runbooks and verified case search with owner, expiry, feedback and dispute log.<br>
**Risk controls** — Pre-cutoff access filtering, deletion propagation. **Test** — Held-out retrieval recall, stale citations, conflicting records and revoked access.<br>
**Value factors** 4 / 4 / 4 / 4 / 5 · **Feasibility factors** 3 / 4 / 3 / 3 / 3 / 2

### 18 · Evidence-linked incident summary

**Incident lead** — Manual postmortems omit uncertainty. Intended benefit — reduce drafting effort.<br>
**Today** — Limited report primitives. **Proposed change** — Deterministic draft from timeline, reviewer signoff and factual corrections.<br>
**Risk controls** — Redact exports, no automatic posting. **Test** — Source fidelity, edit time and unsupported claims.<br>
**Value factors** 4 / 4 / 3 / 4 / 3 · **Feasibility factors** 4 / 5 / 4 / 3 / 4 / 3

### 19 · Read-only Kubernetes, Docker and cloud context

**Platform and DevOps** — Pods rotate and infrastructure events look like app faults. Intended benefit — track workload and region changes.<br>
**Today** — None for customer systems. **Proposed change** — One namespace metadata adapter or curated cloud-event export.<br>
**Risk controls** — No secret reads, exec or container socket. **Test** — Pod replacement, throttling, wrong account and API failure.<br>
**Value factors** 4 / 5 / 3 / 4 / 4 · **Feasibility factors** 2 / 3 / 2 / 3 / 2 / 2

### 20 · Slack or Teams deep links and ownership

**Incident lead** — Users miss handoff context. Intended benefit — meet teams inside existing workflow.<br>
**Today** — No outbound integrations. **Proposed change** — One approved channel, on-call mapping, opt-in routing, expiring links.<br>
**Risk controls** — No evidence bodies in chat, no approvals by emoji. **Test** — Wrong-channel tests, replay, revoked member and delivery failure.<br>
**Value factors** 4 / 4 / 2 / 3 / 2 · **Feasibility factors** 3 / 4 / 3 / 3 / 3 / 2

### 21 · Constrained investigation assistant

**AI engineer and on-call** — Users struggle to interpret conflicting evidence. Intended benefit — potentially improve first-check selection.<br>
**Today** — Prior private model abstentions. **Proposed change** — Read-only typed query templates, runbook retrieval and verified citations with human corrections.<br>
**Risk controls** — Prompt isolation, no shell or tool writes, local-only model. **Test** — Blind comparison with template, latency, hallucinations, refusal and cost.<br>
**Value factors** 3 / 3 / 4 / 5 / 5 · **Feasibility factors** 2 / 2 / 2 / 2 / 3 / 2

### 22 · Compose or self-host install profile

**Pilot administrator** — Native dependencies differ between machines. Intended benefit — repeat setup on Linux.<br>
**Today** — Native setup and CLI. **Proposed change** — Version-pinned local services and readiness validator after demand.<br>
**Risk controls** — No published DB ports or baked secrets. **Test** — Clean Linux install, upgrade, shutdown and credential rotation.<br>
**Value factors** 3 / 3 / 3 / 4 / 2 · **Feasibility factors** 3 / 3 / 3 / 3 / 3 / 3

### 23 · Change-point detector comparison

**ML engineer** — Gradual degradation does not cross a fixed threshold promptly. Intended benefit — earlier useful detection.<br>
**Today** — Simple causal threshold. **Proposed change** — Offline rolling median versus one preregistered change detector.<br>
**Risk controls** — No training on future alerts. **Test** — Detection delay at matched false alarms per service-hour and drift strata.<br>
**Value factors** 3 / 3 / 3 / 4 / 5 · **Feasibility factors** 4 / 4 / 4 / 4 / 5 / 3

### 24 · Ambiguous multi-fault candidate sets

**SRE and applied ML** — Single-root advice obscures simultaneous issues. Intended benefit — expose competing explanations safely.<br>
**Today** — Private conflict veto. **Proposed change** — Set-valued output and coverage-calibrated rejection with source-level disagreement.<br>
**Risk controls** — No action binding from candidate sets. **Test** — Set recall, spurious alternatives, safe abstention under shared causes.<br>
**Value factors** 3 / 4 / 4 / 5 / 5 · **Feasibility factors** 2 / 4 / 3 / 2 / 4 / 2

### 25 · General telemetry warehouse and replacement dashboards

**Platform** — Duplicates mature storage and query surfaces. Intended benefit — little incremental value.<br>
**Today** — Outside scope. **Proposed change** — Would require new query engine, retention and collectors.<br>
**Risk controls** — Unbounded ingestion and privacy burden. **Test** — Require demonstrated unmet query need before reconsideration.<br>
**Value factors** 2 / 1 / 1 / 2 / 1 · **Feasibility factors** 1 / 1 / 1 / 1 / 1 / 1

### 26 · Autonomous command execution or generated runbooks applied directly

**Incident commander** — Unsafe action can amplify outages. Intended benefit — negative expected value today.<br>
**Today** — Prohibited for live systems. **Proposed change** — Would change trust and authorization model.<br>
**Risk controls** — Unacceptable privilege and blast radius. **Test** — No current acceptance route.<br>
**Value factors** 1 / 1 / 1 / 2 / 1 · **Feasibility factors** 1 / 1 / 1 / 1 / 1 / 1

### 27 · Incident prediction and continuous training on unreviewed tickets

**AI team** — Hindsight labels induce false confidence. Intended benefit — unproven benefit.<br>
**Today** — No approved data. **Proposed change** — Would require prospective labels and a training service.<br>
**Risk controls** — Sensitive labels and feedback loops. **Test** — Require prospective utility above preventive heuristics.<br>
**Value factors** 2 / 1 / 2 / 3 / 2 · **Feasibility factors** 1 / 1 / 1 / 1 / 1 / 1

### 28 · Public multitenant SaaS, SDK suite and universal chat query

**Team lead** — Large attack and support surface before demand. Intended benefit — premature distribution.<br>
**Today** — Protected viewer only. **Proposed change** — Would require hosted data plane, lifecycle, API compatibility and billing.<br>
**Risk controls** — Customer data and tenant exposure. **Test** — Reconsider only with paying demand and security review.<br>
**Value factors** 2 / 1 / 1 / 2 / 1 · **Feasibility factors** 1 / 1 / 1 / 1 / 1 / 1
