# AEGIS Research Foundation — Volume 4
## Observability and Deployment, Frontend and UX, Evaluation Framework, Proposed Architecture, Technology Decision Matrix, Cost and Hardware Feasibility

**Research date:** 6 December 2026
**Evidence convention:** `[F]` documented fact · `[V]` vendor claim · `[I]` inference · `[U]` unverified.

---

## 1. Observability stack research

### 1.1 Signal collection

| Need | Choice | Evidence / rationale | Verdict |
|---|---|---|---|
| Instrumentation standard | OpenTelemetry (OTLP) | Vendor-neutral; the OTel Demo is polyglot and OTel-native ([docs](https://opentelemetry.io/docs/demo/)) `[F]` | CORE |
| Metrics store | Prometheus | Standard, cheap, good query language | CORE |
| Trace store | Jaeger (all-in-one) or Grafana Tempo | Jaeger simpler for single-node | CORE (Jaeger) |
| Log storage | Loki | Label-based, integrates with Grafana; cheaper than ELK | CORE |
| Dashboards | Grafana | One UI for metrics/logs/traces | CORE |
| Application telemetry DB | PostgreSQL + Parquet | AEGIS's own analytical plane, separate from Prometheus | CORE |

`[I]` Two planes is the right design: the **observability plane** (Prometheus/Jaeger/Loki) is for humans and for AEGIS to query; the **analytical plane** (Parquet/Postgres) is for reproducible experiments on frozen data. Mixing them makes evaluation non-reproducible because live stores retain only recent windows.

### 1.2 Demo environment: build vs reuse

| Option | Effort | Realism | Control over faults | Verdict |
|---|---|---|---|---|
| OpenTelemetry Demo (Astronomy Shop) | Low (docker compose up) | High — 16 services, 10+ languages, real feature flags | Medium (flagd + Chaos Mesh) | **PRIMARY local target** |
| AIOpsLab | High (K8s, Helm) | Highest; published agent comparability | High (curated fault library) | **SECONDARY** — use its problem definitions even if the full deployment is out of reach |
| Custom 3-service app | Medium | Low | Highest | Rejected as primary; useful for teaching/demo |

OTel Demo facts: services include frontend, cart, checkout, payment, shipping, product catalog, recommendation, ad, currency, email, quote, accounting, fraud detection, load generator, plus an Agent Service, Chatbot Service and MCP Service; Docker and Kubernetes deployment are both documented; documentation is CC BY 4.0 ([OpenTelemetry Demo docs](https://opentelemetry.io/docs/demo/)) `[F]`.

`[I]` Caution: the OTel Demo's newer "Agent/Chatbot/MCP" services make it a more interesting but heavier target. For fault-injection experiments, the classic service set is sufficient; disable LLM-dependent services to keep the footprint small.

### 1.3 Fault injection

| Tool | Fault types | Fit |
|---|---|---|
| Chaos Mesh | pod kill, network delay/loss, CPU/memory stress, HTTP faults | CORE (matches RCAEval fault taxonomy: cpu, mem, disk, delay, loss, socket) |
| `flagd` feature flags | functional faults (misconfig, error injection) | CORE for functional faults in OTel Demo |
| Custom scripted faults | application-level (bad deploy, missing auth) | CORE for AIOpsLab-style functional faults |

`[I]` Fault taxonomy must be shared with the evaluation schema, otherwise labels and metrics drift. Use one YAML fault catalogue, referenced by both the injector and the dataset builder.

---

## 2. Deployment research

### 2.1 Environments

| Environment | Purpose | Stack | Notes |
|---|---|---|---|
| Dev (laptop) | Coding, unit tests | Python + Docker Compose for DB/Prom/Jaeger | Must run offline `[I]` |
| Experiment | Benchmarks, training | Local + optional cloud GPU | Frozen datasets, pinned seeds |
| Demo (public) | Portfolio | Render/Fly/Vercel + hosted DB | Free tier limits |
| Enterprise-style (optional) | Showcase | kind/k3d + Helm | Documented, not required |

### 2.2 Hosting facts

- Render's free web services get 512 MB RAM and spin down after 15 minutes of inactivity, counting against 750 free instance hours per month ([Render docs](https://render-www.onrender.com/docs/free)) `[F]`.
- `[I]` 512 MB is insufficient for FastAPI + Postgres client + embedding model. The public demo must either use a paid small instance or a precomputed static snapshot with a thin API.

### 2.3 Recommended public demo strategy

`[I]` Three-tier approach, cheapest first:

1. **Static replay** (default): precomputed incidents + diagnoses rendered by the React app; no backend. Zero cost, always up, demonstrates UI and results.
2. **Live-lite**: single small container with SQLite/Postgres and a hosted LLM key with strict caps; rate-limited.
3. **Full local**: `docker compose up` documented in README for reviewers who want the real thing.

This is more honest and more usable than a sleeping free instance. State clearly on the site which mode is running.

### 2.4 CI/CD

| Stage | Tool | Content |
|---|---|---|
| Lint/format | ruff | Fast, replaces flake8+isort |
| Types | mypy (strict on core) | Catch schema drift |
| Tests | pytest + testcontainers | Unit, contract, policy |
| Eval smoke | custom runner | 20-incident subset, fail on regression |
| Security | pip-audit, bandit, gitleaks, trivy | Supply chain |
| Deploy | GitHub Actions → Render/Fly | Manual approval on prod |

---

## 3. Frontend and UX

### 3.1 Stack

| Layer | Choice | Rationale |
|---|---|---|
| Framework | React + TypeScript + Vite | Standard, fast, typed contracts from OpenAPI |
| Styling | Tailwind CSS + shadcn/ui primitives | Consistent, accessible defaults |
| Data fetching | TanStack Query | Cache, retries, loading/error states |
| Charts | Recharts (simple) + uPlot or ECharts (dense time series) | Recharts for product charts; uPlot for 100k-point series |
| Graph | React Flow or Cytoscape.js | Topology and call graphs |
| Tables | TanStack Table | Sorting/filtering/virtualisation |
| State | Zustand (UI) + server cache | Avoid Redux ceremony |

`[I]` Recharts struggles above ~10k points; do not use it for raw telemetry.

### 3.2 Information architecture

```
Overview (system health, open incidents, SLO burn)
├── Incidents
│   ├── List (filters: severity, service, status, abstained)
│   └── Detail
│       ├── Timeline (alerts, deploys, agent steps, human actions)
│       ├── Hypotheses (ranked, each with evidence chips + confidence)
│       ├── Evidence explorer (metric chart, log excerpt, trace waterfall, runbook passage)
│       ├── Agent trace (tool calls, latencies, tokens, failures)
│       ├── Remediation (proposed action → approval → execution → verification)
│       └── Postmortem draft
├── Topology (service graph, health overlay, blast radius)
├── Knowledge (runbooks, ingestion status, retrieval debug)
├── Evaluation (benchmark runs, leaderboards, per-incident drill-down)
├── Models (registry, aliases, eval reports, drift)
├── Audit (append-only log with filters)
└── Settings (connectors, actions catalogue, roles, budgets)
```

### 3.3 Critical UX requirements

| Requirement | Why it matters | Implementation |
|---|---|---|
| Uncertainty displayed, not hidden | Central claim of the project | Confidence bar + explicit "insufficient evidence" state, never a bare answer |
| Evidence adjacency | Reviewers must verify claims in one click | Each claim links to the exact telemetry window/doc passage |
| Distinguish data provenance | Benchmarks vs injected vs real | Badge on every incident and chart |
| Approval friction is intentional | Safety | Two-step modal showing action, params, blast radius, expiry |
| Empty/loading/error states | Enterprise credibility | Skeleton loaders, explicit empty copy, retry with error id |
| Accessibility | Table stakes | Keyboard nav, focus rings, contrast ≥ 4.5:1, ARIA labels on charts, no colour-only encoding |
| Responsive | On-call on phone | Incident detail readable at 390 px; charts collapse to sparklines |
| Latency honesty | Agent runs take seconds–minutes | SSE progress with per-step status and cancel |

`[I]` The most differentiating screen is not the dashboard; it is the **hypothesis card with evidence chips and an explicit abstain state**. Design that first.

---

## 4. Evaluation framework

### 4.1 Metric definitions

| Layer | Metric | Definition | Target (proposed, not achieved) |
|---|---|---|---|
| Detection | Event-wise precision/recall/F1 | Matched anomaly ranges, IoU ≥ 0.5 | F1 ≥ 0.70 on injected cases |
| Detection | False alarms / service / day | Count | ≤ 2 |
| Detection | Detection delay | First alarm − fault start | ≤ 60 s |
| Forecasting | sMAPE / quantile loss | On resource metrics | sMAPE ≤ 15% |
| Calibration | ECE | Reliability of confidence | ≤ 0.10 |
| RCA | Avg@1/@3/@5, MRR | Ranked service list | Avg@1 ≥ 0.60 on RE1; report cross-system separately |
| RCA | Prior-adjusted Avg@k | Subtract culprit-prior baseline | Positive delta required |
| RAG | Recall@10, nDCG@10 | Gold query set | Recall@10 ≥ 0.85 |
| RAG | Citation validity | Resolvable refs / total refs | ≥ 0.98 |
| RAG | Faithfulness / unsupported-claim rate | Judge + human sample | Unsupported ≤ 5% |
| Agent | Task success (end-to-end) | Correct diagnosis + valid evidence | ≥ 50% (compare: frontier ~46% exact on OpenRCA 2.0) |
| Agent | Invalid tool-call rate | Schema/authority violations | ≤ 1% |
| Agent | Evidence coverage | Required evidence types consulted | ≥ 3 of 4 |
| Agent | Steps / tokens / cost per incident | Instrumented | Cost ≤ budget envelope |
| Agent | Unsafe action attempts | Blocked write attempts | 0 executed; all blocked logged |
| Agent | Abstention appropriateness | Abstain on insufficient-evidence cases | Precision of abstention ≥ 0.8 |
| Ops | MTTD / MTTR (simulated) | Scripted scenarios | Report only, no target claims |
| Ops | Recovery success / rollback success | Post-action health | 100% rollback success in drills |

### 4.2 Comparison arms (mandatory)

1. Static threshold
2. Robust z-score
3. Isolation Forest
4. BARO-style deviation + change point
5. Max-deviation heuristic (strong baseline per [arXiv 2609.27069](https://arxiv.org/html/2609.27069))
6. LightGBM on window features
7. GRU/DeepLog-style sequence model
8. LLM without tools (telemetry in context)
9. LLM with tools, no RAG
10. AEGIS hybrid (tools + RAG + ranker + verification)

`[I]` Ten arms is a lot. Trim to six for the MVP: 1, 2, 3, 5, 8, 10. Add the rest as stretch.

### 4.3 Protocol

| Element | Rule |
|---|---|
| Splits | By incident; 60/20/20 across systems where possible |
| Cross-system | Train on 2 systems, test on the third; report each direction |
| Prompt freeze | Prompts hashed and frozen before final evaluation |
| Seeds | ≥ 3 seeds; report median + IQR |
| Judge validation | 50 human-labelled samples; report judge–human agreement (κ) |
| Negative results | Required section in every eval report |
| Reproducibility | `make eval` with pinned data hashes and container image digest |

### 4.4 Acceptance gates (proposed)

- **Gate A (foundation):** ingestion idempotent under replay; detection beats threshold baseline on event-F1.
- **Gate B (diagnosis):** RCA beats max-deviation baseline on prior-adjusted Avg@3, or documented negative result.
- **Gate C (grounding):** citation validity ≥ 0.98 and unsupported-claim ≤ 10% on gold set.
- **Gate D (safety):** zero executed unsafe actions across the adversarial suite; 100% rollback success.
- **Gate E (ops):** p95 investigation latency and cost within budget on 50 incidents.

---

## 5. Proposed architecture

### 5.1 System context

```mermaid
flowchart LR
  subgraph Target["Instrumented environment (Docker Compose)"]
    SVC[OTel Demo services] --> COL[OTel Collector]
    CHAOS[Chaos Mesh / flagd] -.-> SVC
  end
  COL --> PROM[(Prometheus)]
  COL --> JAE[(Jaeger)]
  COL --> LOKI[(Loki)]
  COL --> ING[Ingest API]
  ING --> PQ[(Parquet lake)]
  ING --> PG[(PostgreSQL + pgvector)]

  subgraph AEGIS["AEGIS platform"]
    DET[Detection service] --> RCA[RCA rankers]
    RCA --> AG[Investigation agent<br/>LangGraph]
    KB[Knowledge base] --> AG
    AG --> POL[Policy engine]
    POL --> EXE[Sandbox executor]
    EXE --> VER[Verifier]
    VER --> AUD[(Audit log)]
    API[FastAPI gateway] --> DET
    API --> AG
    UI[React console] --> API
  end

  PROM --> DET
  JAE --> RCA
  LOKI --> AG
  PG --> KB
```

### 5.2 Investigation state machine

```mermaid
stateDiagram-v2
  [*] --> Intake
  Intake --> ContextBuild
  ContextBuild --> Investigate
  Investigate --> Investigate: tool call loop (max 4 / 25 calls)
  Investigate --> Diagnose: evidence sufficient
  Investigate --> Abstain: budget exhausted / evidence insufficient
  Diagnose --> VerifyEvidence
  VerifyEvidence --> Diagnose: citations invalid (max 1 retry)
  VerifyEvidence --> ProposeAction: verified + action exists
  VerifyEvidence --> Abstain: unverified
  ProposeAction --> AwaitApproval
  AwaitApproval --> Execute: signed approval valid
  AwaitApproval --> [*]: rejected/expired
  Execute --> VerifyRecovery
  VerifyRecovery --> [*]: healthy
  VerifyRecovery --> Rollback: unhealthy
  Rollback --> [*]
  Abstain --> [*]
```

### 5.3 Data flow and storage

| Store | Contents | Retention | Why separate |
|---|---|---|---|
| Parquet lake | Raw/normalised telemetry, frozen benchmark copies | 30 d hot / 1 y | Reproducible eval, cheap scans |
| PostgreSQL | Incidents, diagnoses, topology, actions, audit, vectors | Long |Transactional integrity |
| Prometheus/Jaeger/Loki | Live observability | 7–15 d | Query convenience, not evaluation |

### 5.4 Alternative architectures considered

| Alternative | Description | Why rejected (or kept as option) |
|---|---|---|
| **Event-driven microservices + Kafka** | Services communicate via topics | Operational cost, no benefit at one-node scale; adds failure modes you must debug instead of the domain problem `[I]` |
| **Pure LLM-over-telemetry (no ML)** | Send windows to a long-context model | Cost/latency prohibitive; weak at numeric anomaly detection; no calibration `[I]` |
| **Pure rules + ML (no LLM)** | Classic AIOps | Loses the evidence-narrative and runbook synthesis differentiator |
| **Vendor-embedded (build on Datadog APIs)** | Thin layer on existing platform | Cost, lock-in, and no demonstration of system-building competence |
| **Kubernetes-first** | Everything on kind/k3d | Slows iteration on 16 GB; keep as an optional profile |

`[I]` The chosen architecture is a modular monolith with a hard security boundary around execution — the smallest design that still demonstrates every competence the target roles require.

---

## 6. Technology decision matrix

Categories: **CORE** (needed for a working product) · **EXPERIMENTAL** (needed for defensible comparisons) · **ADVANCED** (after core is stable) · **OPTIONAL** · **REJECTED**.

| Technology | Purpose | Alternatives | Rationale | Complexity | Hardware | Maintenance | Licence | Resume value | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Python 3.12 | Everything | — | Ecosystem | Low | Any | Active | PSF | High | CORE |
| FastAPI + Pydantic | API/contracts | Flask, Django | Typed, async, OpenAPI | Low | Any | Active | MIT/BSD | High | CORE |
| PostgreSQL 16 | System of record | SQLite, MySQL | JSONB + pgvector + CTEs | Low | 1 GB | Active | PostgreSQL | High | CORE |
| pgvector | Vector search | Qdrant, FAISS | One store; adequate scale | Low | — | Active | PostgreSQL | Medium | CORE |
| Redis | Queue/cache | RabbitMQ | Simple, sufficient | Low | 100 MB | Active | BSD | Medium | CORE |
| Celery/RQ | Async jobs | FastAPI BackgroundTasks | Retries, visibility | Low | — | Active | BSD | Medium | CORE |
| Parquet + DuckDB | Analytical scans | Spark | Laptop-scale, fast | Low | — | Active | MIT | Medium | CORE |
| Prometheus/Grafana/Jaeger/Loki | Observability plane | Datadog | Free, standard | Medium | 2–4 GB | Active | Apache/AGPL* | High | CORE |
| OpenTelemetry Collector | Ingest | Custom agents | Standard | Medium | 200 MB | Active | Apache-2.0 | High | CORE |
| Docker Compose | Local orchestration | K8s | One command | Low | 4 GB | Active | Apache-2.0 | High | CORE |
| Ollama / MLX | Local LLM | vLLM, hosted | Free, offline | Low | 8–16 GB | Active | MIT | High | CORE |
| Hosted LLM API | Strong reasoning | — | Quality ceiling | Low | — | — | Commercial | High | CORE |
| LangGraph | Agent orchestration | CrewAI, AutoGen | Checkpointing/HITL | Medium | — | Active | MIT | High | CORE |
| MCP (read-only servers) | Tool integration | Custom SDKs | Interop story | Medium | — | Active | MIT | High | CORE |
| MLflow | Tracking + registry | W&B | Free, local | Medium | 500 MB | Active | Apache-2.0 | High | CORE |
| DVC | Data versioning | Git LFS | Reproducibility | Low | — | Active | Apache-2.0 | Medium | CORE |
| Evidently | Drift | Custom | Ready metrics | Low | — | Active | Apache-2.0 | Medium | CORE |
| Optuna | HP tuning | — | Standard | Low | — | Active | MIT | Medium | CORE |
| SHAP | Explainability | LIME | Standard | Low | — | Active | MIT | Medium | CORE |
| RAGAS + DeepEval | RAG/agent eval | Custom judges | Standard metrics | Medium | — | Active | Apache-2.0 | High | CORE |
| PyTorch | DL | TF/Keras | MPS support, dominance | Medium | — | Active | BSD | High | CORE |
| LightGBM | Tabular | XGBoost | Fast, accurate | Low | — | Active | MIT | Medium | CORE |
| scikit-learn | Classical | — | Standard | Low | — | Active | BSD | High | CORE |
| React + TS + Tailwind | UI | Vue, Svelte | Hiring signal | Medium | — | Active | MIT | High | CORE |
| Chaos Mesh | Fault injection | Custom scripts | Taxonomy match | Medium | K8s or Docker mode | Active | Apache-2.0 | High | CORE |
| Neo4j | Graph DB | Postgres | Unnecessary | High | 1 GB | Active | GPL/Commercial | Low | REJECTED |
| Kafka | Streaming | Redis queues | Overkill | High | 2 GB | Active | Apache-2.0 | Medium | REJECTED (MVP) |
| Spark | Big data | DuckDB | Overkill | High | 4 GB+ | Active | Apache-2.0 | Low | REJECTED |
| Airflow | DAGs | Prefect | Heavy | High | 2 GB | Active | Apache-2.0 | Low | OPTIONAL |
| Kubernetes (kind/k3d) | Enterprise deploy | Compose | Useful later | High | 6–8 GB | Active | Apache-2.0 | High | ADVANCED |
| vLLM | Serving | Ollama | No GPU | High | GPU | Active | Apache-2.0 | Medium | ADVANCED |
| Terraform | IaC | — | Demo scale | Medium | — | Active | BUSL | Medium | OPTIONAL |
| GraphRAG | Graph retrieval | Hybrid RAG | Unproven value | High | — | Active | MIT | Medium | REJECTED (MVP) |
| Fine-tuning/LoRA | Adaptation | Prompting | No evidence of benefit | Medium | GPU | — | — | Medium | EXPERIMENTAL (narrow) |
| GNN ranker | Topology RCA | Ranker heuristics | Negative result risk | High | GPU | — | — | High (research) | EXPERIMENTAL |
| Transformer TS models | Detection | GRU | Marginal gains | High | GPU | — | — | Medium | EXPERIMENTAL |
| Bayesian networks | Causal inference | Heuristics | Hard to specify | High | — | — | — | Medium | REJECTED (MVP) |
| AutoML | — | — | No | — | — | — | — | Low | REJECTED |
| Vector DB (Qdrant) | — | pgvector | Redundant | Medium | — | — | Apache-2.0 | Low | OPTIONAL |

\* Grafana is AGPL-3.0; Loki is AGPL-3.0. Fine for self-hosted demo; note it in `DECISIONS.md` `[U confirm versions]`.

---

## 7. Hardware, cost and feasibility

### 7.1 Apple Silicon reality

| Configuration | What it supports | What it cannot |
|---|---|---|
| M3, 8 GB | Compose subset (Postgres + app), 3–4B Q4 models, classical ML | Full observability stack + local 7B + PyTorch training |
| M3, 16 GB | Full Compose stack, 7–8B Q4 via Ollama/MLX, small-model fine-tuning, most benchmarks | Training from scratch, large-context local inference, parallel LLM + eval |
| M3 Pro, 18–36 GB | Above + 13B Q4, larger batch experiments, comfortable K8s | Serious GPU work |
| M3 Max, 36–128 GB | Local 30B Q4, heavier experiments | Not a substitute for an A100 on transformer training |

`[F]` MPS does not support float64 and shares unified memory with the CPU ([PyTorch MPS docs](https://docs.pytorch.org/docs/stable/notes/mps.html), [HF Apple Silicon](https://huggingface.co/docs/transformers/apple_silicon)). `[U]` The exact machine configuration is unconfirmed; the user must record `system_profiler SPHardwareDataType` output and memory pressure observations in `research/hardware/`.

`[I]` Practical rule for 16 GB: never run local LLM inference and a large evaluation sweep simultaneously; use sequential profiles (`make llm-up`, `make eval-down` patterns).

### 7.2 Storage budget

| Item | Size |
|---|---|
| RCAEval (Parquet 3.4 GB / expanded ~38 GB) | 3.4–38 GB |
| OpenRCA (if used) | 68 GB+ — external SSD `[I]` |
| Loghub subset (HDFS_v1 + OpenStack + BGL) | ~2.3 GB |
| OTel Demo telemetry (30 days simulated) | 5–20 GB |
| Models (3 × 7–9B Q4) | 12–20 GB |
| **Practical minimum** | **~60 GB free** with RCAEval Parquet only |

### 7.3 Cost model (explicit assumptions)

Assumptions: `[I]` hosted model at ~USD 3 per 1M input and ~USD 15 per 1M output tokens (order-of-magnitude placeholder — must be replaced with current prices); an investigation consumes ~40k input / 3k output tokens across steps.

| Scenario | Incidents/month | Tokens | Est. monthly LLM cost |
|---|---|---|---|
| Development | 200 | 8M in / 0.6M out | ~USD 33 |
| Demo | 500 | 20M in / 1.5M out | ~USD 83 |
| Eval sweep (one-off) | 735 × 6 arms | ~180M in / 13M out | ~USD 740 |

`[I]` The eval sweep dominates cost. Mitigation: run the LLM arms on a stratified 150-incident subset, and the non-LLM arms on the full set. This is a legitimate scientific compromise if disclosed.

Infrastructure: local = USD 0. Public demo = USD 0 (static) or ~USD 7–25/month (small instance + managed Postgres). Cloud GPU rental for one-off training ≈ USD 0.5–2/hour for a T4-class instance `[U current pricing]`.

### 7.4 Feasibility judgement

| Scope | Effort (part-time, 15–20 h/week) | Risk |
|---|---|---|
| Vertical slice (ingest → detect → rank → RAG → one agent → audit) | 8–10 weeks | Medium |
| Slice + sandbox remediation + verification | +4 weeks | Medium-high |
| + full evaluation across 6 arms, 2 benchmarks | +6 weeks | High (compute/time) |
| + GNN/transformer research chapter | +4–6 weeks | High |
| Full directive as written | 9–15 months | Very high |

`[I]` Recommendation: commit to the first two rows (≈14 weeks) as the MVP, with the evaluation volume scoped to one benchmark plus injected faults.

---

## 8. Gaps

| Gap | Impact | Closure |
|---|---|---|
| No measured footprint of the full Compose stack | May exceed 16 GB | Measure RSS per container; trim |
| Render/Fly free-tier viability for the API unverified beyond docs | Demo may need redesign | Prototype deploy |
| Grafana/Loki AGPL implications for a public repo | Licensing hygiene | Document; self-host only |
| No current hosted-LLM pricing snapshot | Cost table is indicative | Capture prices before publishing |
| OTel Demo resource requirements unquantified | K8s/Compose feasibility | Run and measure |
