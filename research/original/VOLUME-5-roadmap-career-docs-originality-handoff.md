# AEGIS Research Foundation — Volume 5
## Development Roadmap and Feasibility, Career Alignment, Repository and Documentation Strategy, Originality and Commercial Potential, Risk Register, Research Gaps, Codex Handoff

**Research date:** 6 December 2026
**Evidence convention:** `[F]` documented fact · `[V]` vendor claim · `[I]` inference · `[U]` unverified.

---

## 1. Feasibility verdict (read this first)

`[I]` The directive describes roughly 20 research areas and a platform with detection, forecasting, RCA, RAG, multi-agent orchestration, sandboxed remediation, MLOps, LLMOps, a full frontend, enterprise security, and a benchmarking programme. Assessed honestly against one developer, part-time, on a laptop:

| Dimension | Assessment |
|---|---|
| Technical feasibility per component | All components are individually feasible |
| Feasibility of the whole as specified | **Not feasible at defensible quality** in a BTech timeframe (9–15 months part-time) |
| Feasible high-quality core | **Yes** — the vertical slice in §3, ~14 weeks |
| Main constraint | Evaluation compute and time, not coding |
| Second constraint | Local hardware (16 GB assumed) |
| Third constraint | Breadth-driven scope creep, which is the failure mode of every ambitious portfolio project |

**Recommendation:** declare an explicit MVP boundary in `README.md` and treat everything outside it as "Phase 2 / research extension". A finished, evaluated, narrow system beats an unfinished broad one in every hiring process.

---

## 2. What "done" means

`[I]` A defensible MVP has all of the following, and nothing else is required:

1. One-command local environment (`make up`) that starts services, telemetry stack, and fault injection.
2. Deterministic ingestion with idempotency and schema validation.
3. Detection with at least two baselines and event-wise metrics.
4. RCA ranking beating (or honestly losing to) a max-deviation baseline, with prior-adjusted and cross-system numbers.
5. A bounded investigation agent with typed tools, checkpoints, and abstention.
6. RAG over runbooks with citation validation and an unsupported-claim metric.
7. One approved, sandboxed remediation action with verification and rollback, plus adversarial tests proving the agent cannot bypass approval.
8. An evaluation harness that regenerates every number in the README.
9. A UI where a reviewer can inspect evidence for any claim.
10. Documentation that states limitations before strengths.

---

## 3. Dependency-aware roadmap

Effort in person-weeks at 15–20 h/week. "Stop condition" means the phase is abandoned or descoped if the condition triggers.

### Phase 0 — Research consolidation (1 week) — *in progress, this document set*

| Item | Detail |
|---|---|
| Objectives | Consolidate volumes 1–5, resolve TBDs, freeze MVP scope |
| Deliverables | `research/*` committed; `DECISIONS.md` seeded with 12 ADRs |
| Acceptance | Every MVP technology has a cited rationale and a rejected alternative |
| Stop condition | If a core benchmark's licence is unusable → switch benchmark before writing code |

### Phase 1 — Foundation (2 weeks)

| Item | Detail |
|---|---|
| Objectives | Repo skeleton, Compose stack, CI, config, logging, tracing of AEGIS itself |
| Technologies | Python 3.12, FastAPI, Postgres, Redis, Docker Compose, ruff, mypy, pytest, GitHub Actions |
| Deliverables | `make up`, health endpoints, migration pipeline, CI green, ADR-001..005 |
| Tests | Contract tests for API, migration up/down, container health |
| Acceptance | Cold clone → `make up` → `/health` returns 200 in < 5 min |
| Risks | Docker memory pressure on 16 GB → start with DB+app only; add observability later |
| Stop condition | If Compose exceeds ~6 GB idle, restructure before continuing |

### Phase 2 — Data and ingestion (2 weeks)

| Item | Detail |
|---|---|
| Objectives | OTLP/log/metric ingest, normalisation to the unified schema, Parquet lake, replay |
| Deliverables | Ingest API, normaliser, dead-letter table, dataset builder for RCAEval + Loghub subset, data cards |
| Tests | Idempotent replay (same input twice → same row count), schema rejection, late-data handling |
| Acceptance | 1M records ingested; replay produces zero duplicates; `DATA_POLICY.md` complete |
| Risks | Loghub licence ambiguity → document research-use only |
| Stop condition | If RCAEval cannot be loaded within disk budget, use the 3-suite Parquet subset only |

### Phase 3 — Detection (2 weeks)

| Item | Detail |
|---|---|
| Objectives | Robust-z, Isolation Forest, event-wise evaluation, alert dedup |
| Deliverables | Detection service, metric definitions, first results table, calibration report |
| Tests | Known-fault recall, false alarm rate on quiet windows, drift injection |
| Acceptance | Beats static threshold on event-F1 by a stated margin, or documented negative result |
| Risks | Point-adjustment temptation → forbid in `EVALUATION_PLAN.md` |
| Stop condition | If detection F1 < 0.5 with all methods, revisit feature/window design |

### Phase 4 — RCA ranking (3 weeks)

| Item | Detail |
|---|---|
| Objectives | Deviation ranker, topology ranker, BARO-style attribution, prior-adjusted evaluation, cross-system holdout |
| Deliverables | Ranker module, leaderboard, per-fault-type breakdown, negative-result section |
| Tests | Leakage tests (prior-only, name-only), split integrity assertions |
| Acceptance | Prior-adjusted Avg@3 reported for all arms; max-deviation baseline included |
| Risks | Benchmarks favouring priors → report it rather than hide it |
| Stop condition | If cross-system transfer is near-zero for all learned methods, pivot to heuristic-plus-evidence framing |

### Phase 5 — Knowledge and RAG (2 weeks)

| Item | Detail |
|---|---|
| Objectives | Runbook corpus, hybrid retrieval, reranking, citation validation, gold Q/A set |
| Deliverables | Ingestion pipeline, retrieval service, 80-question gold set with verified passages, RAGAS report |
| Tests | Recall@10, nDCG@10, citation resolvability, prompt-injection corpus |
| Acceptance | Recall@10 ≥ 0.85 on gold set; citation validity ≥ 0.98 on 50 generations |
| Risks | Corpus too small to be meaningful → synthesise realistic runbooks from public docs, labelled as synthetic |
| Stop condition | If retrieval quality plateaus below 0.7, fix chunking/metadata before adding generation features |

### Phase 6 — Investigation agent (3 weeks)

| Item | Detail |
|---|---|
| Objectives | LangGraph graph, typed tools, bounded loops, checkpointing, abstention, agent evaluation |
| Deliverables | Agent service, tool registry, trajectory logs, 50-incident agent eval |
| Tests | Budget enforcement, invalid tool-call rejection, resume-after-kill, injection resistance |
| Acceptance | Task success ≥ 50% on labelled set; zero unblocked write attempts; resumption works |
| Risks | Local model tool-calling weakness → default to hosted model for the reasoning node, local for extraction |
| Stop condition | If task success < 30% after two iterations, reduce scope to "evidence assembly + hypothesis list" (still valuable) |

### Phase 7 — Safe remediation (2 weeks)

| Item | Detail |
|---|---|
| Objectives | Action catalogue, policy engine, approval tokens, sandbox executor, verification, rollback |
| Deliverables | 3 actions (e.g. restart service, scale replicas, toggle feature flag), policy tests, audit chain |
| Tests | Tampered params, expired approval, replay, unregistered action, forced-failure rollback |
| Acceptance | Adversarial suite passes 100%; every execution produces a verification artefact |
| Risks | Docker-in-Docker sandbox complexity → use a dedicated compose network + no prod credentials |
| Stop condition | If sandbox isolation cannot be demonstrated, ship "dry-run verification" only and say so |

### Phase 8 — MLOps/LLMOps (2 weeks)

| Item | Detail |
|---|---|
| Objectives | MLflow tracking/registry with aliases, DVC, eval gate in CI, drift monitor, model cards |
| Deliverables | Registry UI view, CI gate, champion/challenger drill, rollback demo |
| Tests | Gate fails a deliberately worse model; alias switch changes served version |
| Acceptance | Full promotion + rollback demonstrable in < 10 minutes |
| Risks | Tool sprawl → one MLflow instance, no separate serving stack |
| Stop condition | If MLflow adds > 1 GB idle footprint, run it in an on-demand profile |

### Phase 9 — Frontend (3 weeks)

| Item | Detail |
|---|---|
| Objectives | Incident list/detail, hypotheses with evidence, agent trace, approval flow, evaluation and model views |
| Deliverables | React app, SSE progress, accessibility pass, static replay build |
| Tests | Playwright happy path + approval flow + abstain state; axe accessibility scan |
| Acceptance | Reviewer can trace any claim to evidence in ≤ 2 clicks; keyboard-only flow works |
| Risks | Over-building dashboards → prioritise the hypothesis card and approval flow |
| Stop condition | If time is short, ship incident detail + evaluation views only |

### Phase 10 — Security hardening and red team (1–2 weeks)

| Item | Detail |
|---|---|
| Objectives | Threat model implemented, injection corpus, secret scanning, dependency audit, RBAC |
| Deliverables | `THREAT_MODEL.md` with test evidence, red-team report, SBOM |
| Tests | 30-case adversarial suite across LLM01–LLM10 and ASI01–ASI09 |
| Acceptance | No high-severity unmitigated finding; all mitigations have a test |
| Risks | Security theatre → every control must map to an executable test |

### Phase 11 — Benchmarking and write-up (2–3 weeks)

| Item | Detail |
|---|---|
| Objectives | Freeze prompts, run 6 arms, statistical tests, write the technical report |
| Deliverables | Reproducible results, figures, limitations section, blog post |
| Tests | `make reproduce` regenerates tables within tolerance |
| Acceptance | Third party can reproduce one table from a clean clone |
| Risks | Compute cost → stratified subset for LLM arms, disclosed |

### Phase 12 — Portfolio and interview preparation (1 week)

| Item | Detail |
|---|---|
| Objectives | README, demo video, architecture narrative, failure stories, mock interview Q&A |
| Deliverables | 3-minute demo, 10-minute deep dive, "what I would do differently" note |

### Critical path and MVP boundary

```
P0 → P1 → P2 → P3 → P4 → P6 → P7 → P11
                 └→ P5 ──┘
P8, P9, P10 can run in parallel after P6 but must not delay P11.
```

**MVP = P0–P7 + P11 (≈ 17 weeks).** P8–P10 are "strongly recommended" and can be compressed. Anything in the directive not listed above is Phase 2+.

### Stretch / research extensions (post-MVP)

| Extension | Why it is interesting | Cost |
|---|---|---|
| GNN ranker with prior-separated ablation | Direct engagement with the negative result | 4 weeks |
| Cost/quality Pareto across 4 models | Practical, rarely published | 2 weeks |
| Cross-system transfer study (3 systems × 3 directions) | Genuine research contribution | 3 weeks |
| AIOpsLab integration and comparison with published agents | External validity | 4 weeks |
| Fine-tuned log classifier vs prompted baseline | Tests the fine-tuning assumption | 2 weeks |

---

## 4. Career alignment

### 4.1 What employers actually ask for (verified postings)

| Posting | Role | Requirements extracted |
|---|---|---|
| [Apple — ML Engineer, GenAI](https://jobs.apple.com/en-us/details/200694948/machine-learning-engineer-gen-ai) | GenAI applications | LLMs, RAG, prompt engineering, agentic workflows; fine-tuning and inference optimisation; SLM exploration; systematic evaluation of accuracy/performance/reliability; LangChain/LlamaIndex; 3+ years, Master's |
| [Capgemini — LLMOps Engineer, Bangalore](https://careers.capgemini.com/job/Bangalore-LLMops-Engineer/1422928833/) | LLMOps | End-to-end ML pipelines; CI/CD for ML; monitoring/logging; model serving (TF Serving/TorchServe); guardrail and bias audits; cost/performance optimisation from LLMOps data |
| [Deltek — AI DevOps Engineer](https://careers.deltek.com/job/24032622/ai-devops-engineer-remote/) | LLMOps/platform | Prompt management, evaluation, versioning, release, rollback; LLM gateways across providers; multi-model serving |
| [Mercedes-Benz — AI/ML Engineer](https://jobs.mercedes-benz.com/en/aiml-engineer-247844-mer0004al6) | Applied AI | LLM apps, agents, RAG, classical ML on AWS |
| FDE role descriptions ([FDE Council](https://www.fdecouncil.com/insights/forward-deployed-engineer-job-description/), [learnfde.dev](https://learnfde.dev/blog/forward-deployed-engineer-job-description.html)) | Forward Deployed Engineer | Customer discovery, scoping, integrating with customer data/APIs/identity, building evals and monitoring, acceptance testing, measurable outcomes |

`[F]` for posting content; postings change and must be re-verified at application time.

India market context (secondary sources, treat as directional): entry-level ML packages reported around ₹16 LPA versus typical fresher packages ([Careerindia summarising CIEL HR](https://www.careerindia.com/news/ml-genai-fresher-salaries-2026-top-paying-roles-hiring-hubs-011-69481.html)) `[V]`; agentic-AI talent demand reported up ~260% ([ETCFO](https://cfo.economictimes.indiatimes.com/news/cfo-tech/demand-for-agentic-ai-talent-rises-260-as-enterprises-embrace-ai-report/133991622)) `[V]`.

### 4.2 Technology-to-role mapping

| AEGIS component | Demonstrates | Roles it serves | Artefact a reviewer can inspect |
|---|---|---|---|
| Ingestion + schema + Parquet lake | Data engineering, schema design, idempotency | Data Engineer, AI Backend | `SCHEMA.md`, replay test, data cards |
| Detection service | Classical ML, time-series, evaluation rigour | ML Engineer, Data Scientist | Results table with baselines, calibration plot |
| Deep sequence model | DL fundamentals, PyTorch, MPS constraints | DL Engineer, AI Research | Ablation + negative-result writeup |
| RCA rankers | Graph reasoning, causal caution, ranking metrics | ML/Applied AI | Prior-adjusted leaderboard, cross-system transfer |
| Hybrid RAG | Retrieval engineering, embeddings, evaluation | GenAI Engineer, NLP Engineer | Recall@k, citation validity, RAGAS report |
| Investigation agent | Agentic design, tool schemas, bounded execution | Agentic AI Engineer | Agent trace, budget enforcement tests |
| Policy + sandbox + verification | Security engineering, safe autonomy | AI Platform, SRE-adjacent | Threat model, adversarial suite results |
| MLOps lifecycle | Registry, gates, drift, rollback | MLOps/LLMOps | Champion/challenger drill recording |
| Observability stack | OTel, Prometheus, Grafana, tracing | SRE, Platform | Compose topology, dashboards |
| Frontend | Product engineering, UX for uncertainty | AI Product/FDE | Live demo, accessibility report |
| Configurable connectors + acceptance tests | Customer adaptation, scoping | Forward Deployed Engineer | `connectors/` abstraction, acceptance-test harness |
| Evaluation harness | Scientific method, reproducibility | Research Engineer | `make reproduce` |

### 4.3 FDE capability without fictional customers

`[I]` Demonstrate FDE competence through **configurability and documented adaptation**, not invented engagements:

- A `tenant.yaml` describing SLOs, services, action catalogue, and knowledge sources — proving the system is adaptable rather than hardcoded.
- An **acceptance test pack** per tenant: expected detections, expected diagnoses, expected action outcomes.
- A **discovery template**: questions asked of a new environment (what are your SLIs, what is safe to restart, who approves).
- A short case study written as "adapting AEGIS to a synthetic second environment (Sock Shop)" — honest, verifiable, and structurally identical to a customer deployment.

---

## 5. Repository and documentation strategy

### 5.1 Proposed structure

```
aegis/
├── README.md                     # what/why/how, results up front, limitations
├── AGENTS.md                     # instructions for coding agents (Codex)
├── docs/
│   ├── PRD.md                    # scope, users, non-goals  (merges product requirements + requirements traceability)
│   ├── ARCHITECTURE.md           # system design, C4-ish diagrams, boundaries
│   ├── DESIGN.md                 # UX/UI decisions (merge with APP_FLOW.md)
│   ├── SCHEMA.md                 # canonical entities + API payloads (merge API_CONTRACTS here)
│   ├── MODEL_PLAN.md             # models, features, training, promotion
│   ├── DATA_POLICY.md            # licences, provenance, retention, PII
│   ├── SECURITY.md               # controls  (merge ACCESS_CONTROL; THREAT_MODEL separate)
│   ├── THREAT_MODEL.md           # STRIDE + LLM/agentic risks + tests
│   ├── EVALUATION_PLAN.md        # metrics, splits, gates  (merge TEST_PLAN's eval parts)
│   ├── TEST_PLAN.md              # unit/integration/contract/red-team matrices
│   ├── DEPLOYMENT.md             # local/demo/advanced profiles
│   ├── PHASES.md                 # roadmap + acceptance criteria  (merge TRACKER)
│   ├── DECISIONS.md              # ADR log  (merge RULES + MEMORY)
│   ├── RISK_REGISTER.md
│   └── WORKLOG.md
├── research/                     # this document set + source registry
├── src/aegis/                    # ingest, detect, rca, knowledge, agent, policy, exec, eval, api
├── web/                          # React app
├── eval/                         # harness, datasets manifests, results
├── deploy/                       # compose, k8s (advanced), dashboards
└── tests/
```

### 5.2 Document consolidation (directive asked which to merge)

| Directive document | Recommendation | Reason |
|---|---|---|
| README.md | Keep | Entry point, results, limitations |
| AGENTS.md | Keep | Operating contract for Codex; short and imperative |
| PRD.md | Keep, merge `REQUIREMENTS_TRACEABILITY.md` into it as a table | Traceability without a PRD is a spreadsheet with no anchor |
| ARCHITECTURE.md + TECHNICAL_ARCHITECTURE.md | **Merge into one** | Two architecture docs inevitably contradict |
| DESIGN.md + APP_FLOW.md | **Merge** | Same subject: UX decisions and flows |
| SCHEMA.md + API_CONTRACTS.md | **Merge** (schema first, endpoints second) | Prevents drift between data model and API |
| MODEL_PLAN.md | Keep | Distinct lifecycle content |
| DATA_POLICY.md | Keep | Licences/provenance is a legal-ish artefact |
| SECURITY.md + ACCESS_CONTROL.md | **Merge** | One control surface |
| THREAT_MODEL.md | Keep separate | Needs different review cadence |
| EVALUATION_PLAN.md + TEST_PLAN.md | Keep separate but cross-link | Evaluation = science; testing = engineering |
| DEPLOYMENT.md | Keep | — |
| PHASES.md + TRACKER.md | **Merge** (phases with status column) | A tracker duplicating phases drifts |
| RULES.md + MEMORY.md + DECISIONS.md | **Merge into DECISIONS.md + AGENTS.md** | "Memory" as a doc is a stale-state generator; use ADRs and git history |
| RISK_REGISTER.md | Keep | — |
| WORKLOG.md | Keep, short entries | Interview narrative source |

### 5.3 Source-of-truth hierarchy

```
1. Code + tests                     (what is true)
2. DECISIONS.md (ADRs)              (why it is true)
3. EVALUATION_PLAN + eval results   (what is proven)
4. ARCHITECTURE.md                  (how it fits together)
5. SCHEMA.md                        (data/API contracts)
6. PRD.md                           (what it is for)
7. README.md                        (summary; never authoritative)
8. research/                        (evidence behind decisions; time-stamped)
```

`[I]` Rule to enforce in `AGENTS.md`: when docs and code disagree, code wins and the doc must be fixed in the same PR. AEGIS should not maintain two truths.

### 5.4 Research directory contents (this deliverable)

```
research/
├── 00-README.md
├── VOLUME-1-problem-industry-competitors.md
├── VOLUME-2-literature-datasets-models-rca.md
├── VOLUME-3-genai-agents-security-backend-mlops.md
├── VOLUME-4-architecture-deployment-frontend-evaluation.md
├── VOLUME-5-roadmap-career-docs-originality-handoff.md
├── SOURCE-REGISTRY.md
└── (later) dataset-cards/, benchmark-runs/, hardware/
```

---

## 6. Originality and commercial potential

### 6.1 Classification (required by the directive)

| Category | Items |
|---|---|
| **Established methods** (not novel) | Robust-z, Isolation Forest, LightGBM, DeepLog, LogBERT, BARO, MicroRank, TraceRCA, RAG with hybrid retrieval, LangGraph checkpointing, Davis-style topology RCA, human-in-the-loop approval |
| **Engineering integration** (where AEGIS can claim competence) | Unified incident schema across benchmarks; prior-adjusted + cross-system evaluation harness; claim-level citation validation as a gate; policy engine separated from the LLM; verification/rollback artefacts; cost-per-correct-diagnosis metric |
| **Proposed novel contributions** (honest, modest) | (a) Evidence-sufficiency scoring tied to calibrated abstention, evaluated as a first-class outcome; (b) "diagnosis cost curve" — accuracy vs tokens vs latency for RCA; (c) public replication of the graph-structure negative result with an added masking study |
| **Speculative** | Learned action selection with verified outcomes; cross-tenant transfer of incident priors; automated runbook synthesis from incident history |

### 6.2 Commercial assessment

`[I]` Commercial potential is **low as a product** and **high as a hiring artefact**:

- The buyer's problem is solved by incumbents with native telemetry access (Datadog, Dynatrace, PagerDuty). A standalone OSS platform has no data advantage and no distribution `[I]`.
- Realistic paths: (a) internal tooling at a company with messy telemetry; (b) an evaluation/benchmark project adopted by researchers; (c) a specialised vertical (e.g. on-prem/air-gapped regulated environments where SaaS observability is prohibited) — the only segment where "runs fully local" is a genuine wedge `[I]`.
- No revenue projections are made. Any adoption claim would require pilot evidence that does not yet exist.

**Positioning sentence for the README:** "AEGIS is a reproducible reference implementation for evidence-grounded incident diagnosis, built to be evaluated rather than trusted."

---

## 7. Risk register

| ID | Risk | Likelihood | Impact | Mitigation | Trigger |
|---|---|---|---|---|---|
| R1 | Scope creep prevents completion | High | Critical | Frozen MVP, phase stop conditions, public scope statement | Phase 4 slipping > 2 weeks |
| R2 | Baselines beat AEGIS | Medium | High | Pre-commit to publishing negative results; frame project as evaluation | Prior-adjusted delta ≤ 0 |
| R3 | Local hardware insufficient | Medium | High | Sequential profiles; cloud burst for evals; reduce benchmark subset | OOM twice in a week |
| R4 | Benchmark licence/access blocks use | Medium | High | Verify before Phase 2; RCAEval MIT as primary | Licence unclear at ingestion |
| R5 | LLM cost overrun during eval | Medium | Medium | Stratified subset; local models for bulk; hard budget cap | Sweep estimate > budget |
| R6 | Agent unreliability (<30% success) | Medium | High | Descope to evidence assembly; improve tools not agents | Two failed iterations |
| R7 | Security control is theatre | Medium | High | Every control has an executable test | Control without test |
| R8 | Benchmark leakage inflates results | High | Critical | Prior-only/name-only ablations; incident-level splits | Prior baseline > 0.9 |
| R9 | Documentation/implementation drift | High | Medium | Single source of truth hierarchy; doc fix in same PR | Review finds mismatch |
| R10 | Vendor API/pricing churn | High | Low | Abstraction layer; record dates with prices | Price change |
| R11 | Demo hosting limits | Medium | Low | Static replay default | Free instance sleeps |
| R12 | Reputational risk from overstated claims | Medium | High | Provenance badges; "no real enterprise incidents" statement | Any unlabelled synthetic result |

---

## 8. Outstanding questions and research gaps

| # | Question | Why unresolved | How to resolve |
|---|---|---|---|
| 1 | Exact M3 configuration and RAM | Not provided | `system_profiler` output + memory-pressure log |
| 2 | Is AIOpsLab runnable on 16 GB? | Not tested | Try a single problem on kind; measure |
| 3 | OpenRCA licence and download size/terms | Not verified | Check repo/docs |
| 4 | Does the graph negative result replicate? | Single preprint | Local replication on RE1 |
| 5 | Local model tool-calling reliability | Not measured | 50-task tool-calling eval |
| 6 | Which hosted model gives best cost/quality for RCA | Not measured | Pareto sweep on 150 incidents |
| 7 | Whether pgvector suffices at corpus scale | Unmeasured | Recall@k + P95 latency at 100k chunks |
| 8 | Real-world transfer of injected-fault results | Unknowable here | Explicitly disclaim; seek real incident logs if possible |
| 9 | Whether abstention thresholds generalise across systems | Unmeasured | Cross-system calibration test |
| 10 | Remediation verification criteria for each action | Not designed | Define health predicates per action in Phase 7 |

---

## 9. INDEPENDENT CODEX RESEARCH AND VERIFICATION HANDOFF

### 9.1 Sources to verify independently

1. Uptime Institute Annual Outage Analysis 2025 (PDF) — confirm the 53%, 23%, 119-outage and cyberattack figures in context.
2. ITIC 2025 reliability report — extract the actual hourly downtime cost distribution rather than the summary.
3. OpenRCA site + ICLR 2025 paper — confirm dataset size, licence, and whether 2.0 is separately downloadable.
4. arXiv 2609.27069 — confirm it is a preprint, check for a published version, and verify the p-values and Avg@5 numbers.
5. AIOpsLab MLSys 2025 paper + repo — confirm licence, prerequisites, and whether `kind` on 16 GB is supported.
6. RCAEval repo — confirm MIT terms and third-party baseline licences; verify disk footprint after extraction.
7. MCP specification (current dated revision) — confirm authorisation guidance language.
8. OWASP Agentic Top 10 2026 — confirm ASI numbering and full list.
9. Render/Fly/Neon free-tier docs — confirm current limits at deployment time.
10. MLflow docs — confirm model-stage deprecation status and alias semantics in the pinned version.

### 9.2 Repositories to inspect at implementation level

| Repo | Inspect for |
|---|---|
| microsoft/AIOpsLab | Agent interface signature, problem schema, fault catalogue, evaluator implementation |
| microsoft/OpenRCA | Data access code, prompt harness, scoring |
| phamquiluan/RCAEval | Baseline implementations (BARO, MicroRank, TraceRCA), data loaders, split logic |
| logpai/loghub | Licence file presence, dataset checksums |
| NetManAIOps/OmniAnomaly | SMD preprocessing, POT thresholding implementation |
| opentelemetry-demo | Compose profile sizes, feature-flag catalogue, service dependency map |
| langchain-ai/langgraph | PostgresSaver API, interrupt semantics in the pinned version |
| pgvector/pgvector | HNSW build parameters, index memory estimates |
| microsoft/agent-framework (or AutoGen) | Only to justify rejection in `DECISIONS.md` |

### 9.3 Datasets whose accessibility and licences must be validated

- RCAEval (Hugging Face Parquet vs Zenodo archive; extraction size)
- OpenRCA / OpenRCA 2.0
- Loghub (research-only terms; no redistribution)
- SMD via OmniAnomaly
- TrainTicketTrace (Zenodo record terms)
- OTel Demo generated telemetry (self-owned; no licence issue)

### 9.4 Technologies requiring compatibility experiments

| Experiment | Pass criterion |
|---|---|
| PyTorch MPS on the target models | Training runs without float64 ops; speedup measured |
| Ollama/MLX 7–9B Q4 alongside Postgres + Prometheus | No swapping; p95 latency recorded |
| Full Compose stack idle footprint | < 6 GB |
| RCAEval RE1 suite on laptop | Completes < 2 h, < 16 GB RAM, < 40 GB disk |
| kind/k3d + AIOpsLab single problem | Completes without OOM |
| LangGraph PostgresSaver resume after kill | State restored, no duplicate tool calls |
| pgvector at 100k chunks | Recall@10 ≥ 0.9, P95 < 100 ms |

### 9.5 Architecture decisions still unresolved

1. Hosted-model default vs local-only default for the reasoning node (depends on cost and tool-calling tests).
2. Whether to use AIOpsLab as the online harness or OTel Demo + own injector.
3. Whether remediation targets a sandboxed replica of the demo or a disposable namespace.
4. Whether MLflow runs as a persistent service or an on-demand profile.
5. Whether the frontend ships a static replay build as the public demo.
6. Whether to attempt OpenRCA at all given 68 GB+ storage.

### 9.6 Hardware feasibility checks

- Record exact machine spec and RAM.
- Measure memory pressure during: Compose stack; local LLM; training; eval sweep.
- Establish a maximum concurrent-profile policy.
- Decide cloud burst budget for evaluation only.

### 9.7 Research claims requiring reproduction

- Graph structure gives no reliable RCA gain (arXiv 2609.27069) — replicate RE1 numbers.
- Culprit prior reaches ~0.997 AC@5 in-distribution — replicate.
- Max-deviation heuristic ~0.797 Avg@5 across systems — replicate.
- DeepLog/LogBERT reported F1 on HDFS — reproduce one baseline.
- Point-adjustment inflation — demonstrate on your own detector to justify metric choice.

### 9.8 Security questions needing further investigation

1. Can indirect prompt injection in a log line cause a tool call with attacker-controlled parameters? Test.
2. Does the policy engine hold any credential the LLM path can reach? Audit.
3. Is tenant isolation enforced in SQL, or only in prompt text? Verify.
4. Are approval tokens single-use and bound to action hash? Test replay.
5. Does the sandbox have network egress? Verify and restrict.
6. Are secrets redacted before any hosted-model call? Test with planted canaries.

### 9.9 Assumptions requiring validation

- Fault injection reproduces realistic failure propagation (partially checkable against AIOpsLab's published problems).
- Runbook corpora can be assembled legally from public documentation.
- Synthetic runbooks are sufficient for retrieval evaluation (must be labelled synthetic).
- A 7–9B local model is adequate for extraction tasks.
- One developer can sustain 15–20 h/week for 16 weeks.

### 9.10 Research files to save in GitHub

`research/00-README.md`, the five volumes, `SOURCE-REGISTRY.md`, plus per-dataset cards and benchmark-run reports as they are produced. Keep timestamps — the research is a point-in-time artefact.

### 9.11 Conditions before generating canonical documentation

1. MVP scope frozen and written into `PRD.md` (including explicit non-goals).
2. Hardware profile measured and recorded.
3. Benchmark licences verified.
4. Architecture alternatives reviewed and one chosen with ADR.
5. Every CORE technology has an evidence link in `DECISIONS.md`.
6. Security boundary (LLM proposes / policy authorises / sandbox executes / verifier judges) accepted.

### 9.12 Conditions before implementation begins

1. `DATA_POLICY.md` approved with provenance and licence entries.
2. `EVALUATION_PLAN.md` frozen, including forbidden metrics (point-adjusted F1 alone).
3. CI skeleton green on an empty repo.
4. Tool registry schema defined before any agent code.
5. Action catalogue schema and approval token design reviewed.
6. Baseline implementations (max-deviation, robust-z, Isolation Forest) specified, since they define success.

---

## 10. Final recommendations

1. **Cut scope to the vertical slice.** 17 weeks, one benchmark, one demo environment, six comparison arms.
2. **Lead with evaluation, not architecture.** The repo's front page should show a results table with baselines and a limitations section.
3. **Keep the diagnostic stack boring.** Robust statistics + Isolation Forest + topology ranker + LLM with tools. Graph neural networks are a chapter, not a component.
4. **Make abstention a feature.** Calibrated refusal is more credible and more useful than confident guessing, and the benchmarks support that framing.
5. **Treat remediation as a security problem first.** Action registry, out-of-band authorisation, sandbox, verification, rollback, audit.
6. **Publish the negative results.** They are the strongest evidence of engineering maturity available to a candidate.
7. **Remove novelty and patent language.** Claim reproducibility and evidence discipline instead.
8. **Document the hardware honestly.** State what was run on a laptop and what was not.
