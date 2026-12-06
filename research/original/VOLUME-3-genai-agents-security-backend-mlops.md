# AEGIS Research Foundation — Volume 3
## Generative AI and RAG, Agentic AI, Security and Threat Model, Data Engineering and Backend, MLOps and LLMOps

**Research date:** 6 December 2026
**Evidence convention:** `[F]` documented fact · `[V]` vendor claim · `[I]` inference · `[U]` unverified.

---

## 1. Generative AI, NLP and retrieval

### 1.1 Model choice: the real constraint

AEGIS needs two kinds of model calls: (a) high-volume, low-stakes extraction/classification; (b) low-volume, high-stakes diagnosis synthesis. Treating them with one model is the most common cost mistake `[I]`.

| Option | Strengths | Constraints | Role |
|---|---|---|---|
| **Local 7–9B instruct (Q4/Q8 via Ollama/MLX)** | Free, private, offline, reproducible | 8–16 GB unified memory limits context and speed; weaker tool-calling reliability `[I]` | Default for extraction, summarisation, dev loop |
| **Hosted frontier model** | Best reasoning, long context, reliable tool calls | Cost per incident, data-egress policy, non-determinism | Final diagnosis synthesis, evaluation judge |
| **Small local classifier (fine-tuned)** | Deterministic, fast | Needs labels | Log template classification, severity tagging |

- On Apple Silicon, MLX is generally the strongest backend and llama.cpp's Metal path is a solid alternative; Ollama is convenient and, per one 2026 benchmark, no longer meaningfully slower than llama.cpp on Apple hardware ([ModelPiper benchmark](https://modelpiper.com/blog/ollama-vs-llamacpp-benchmark-mac)) `[V]`.
- A comparative study of MLX, MLC-LLM, Ollama, llama.cpp and PyTorch MPS measures TTFT, throughput, latency percentiles and long-context behaviour across the Qwen-2.5 family ([arXiv 2511.05502](https://web3.arxiv.org/abs/2511.05502)) — use it as the methodology template, replicate on the actual machine `[F preprint]`.
- vLLM's advantage is continuous batching under concurrency: a T4 benchmark reports ~793 tok/s for vLLM vs ~41 tok/s for Ollama on Qwen2.5-7B ([bex.co summary](https://bex.co/blog/2026/08/21/vllm-vs-ollama-pagedattention-throughput-gpu-inference)) `[V]`, and Red Hat's benchmark frames Ollama for prototyping and vLLM for production serving ([Red Hat](https://developers.redhat.com/articles/2025/08/08/ollama-vs-vllm-deep-dive-performance-benchmarking)) `[V]`.
- `[I]` Decision: **Ollama/MLX for local dev and batch experiments; hosted API behind an abstraction layer for evaluation runs; no vLLM in the MVP** (no GPU server, single user). Document the vLLM path as an enterprise upgrade.

### 1.2 Retrieval architecture

| Component | Recommendation | Rationale | Alternative rejected |
|---|---|---|---|
| Chunking | Structure-aware (markdown headers, runbook sections), 300–600 tokens, 10–15% overlap | Runbooks are procedural; section integrity matters more than fixed size `[I]` | Fixed 512-token windows (splits procedures) |
| Sparse retrieval | BM25 | Exact error codes, service names, CLI flags | — |
| Dense retrieval | Embeddings in pgvector (HNSW) | One datastore; adequate at <10⁶ chunks | Qdrant/FAISS/Chroma as separate services |
| Fusion | Reciprocal rank fusion | No tuning, robust | Weighted score fusion (needs calibration) |
| Reranking | Small cross-encoder (e.g. MiniLM-class) top-50 → top-8 | Cheap, large precision gain `[I]` | LLM reranking (cost, latency) |
| Metadata filters | service, env, doc_type, version, last_verified | Prevents stale/topically-wrong runbooks | None |
| Query rewriting | Single rewrite step using incident entity names | Improves recall for terse queries | Multi-hop expansion loops (unbounded) |
| GraphRAG | Not in MVP | Expensive indexing; value unproven for runbooks `[I]` | — |

**Vector store evidence.** Benchmarks conflict: one 2026 comparison reports pgvectorscale at 471.57 QPS vs Qdrant at 41.47 QPS on a single node ([Actian summary](https://www.actian.com/blog/developer/state-of-vector-databases-q2-2026/)) `[V]`, while an academic evaluation finds Qdrant fastest at 4.55 ms P50 with pgvector showing the tightest tail ratio ([arXiv 2608.12812](https://arxiv.org/html/2608.12812)) `[F preprint]`. `[I]` Conclusion: benchmark claims are configuration-dependent and not decision-grade. Choose pgvector for operational simplicity, then measure recall@k and P95 latency on the actual corpus. Do not justify the choice with a borrowed benchmark.

### 1.3 Grounding, citations and hallucination control

AEGIS's differentiator is claim-level grounding. Design:

1. **Structured output**: every diagnosis emits `hypotheses[]` where each has `claim`, `evidence_refs[]`, `confidence`, `counter_evidence[]`.
2. **Citation validation (deterministic)**: each `evidence_ref` must resolve to a retrieved artefact ID present in the prompt context; unresolved refs are rejected before display.
3. **Claim-level entailment check**: a second, cheaper model scores each claim against its cited evidence (supported / partial / unsupported). Report unsupported-claim rate.
4. **Abstention rule**: if evidence coverage < threshold or confidence < calibrated threshold, return `insufficient_evidence` with what was checked.
5. **Prompt-injection containment**: telemetry and documents are untrusted. Wrap in delimiters, strip instruction-like patterns, never place retrieved text in the system prompt, and require tool calls to pass schema validation.

`[I]` Step 2 is cheap and catches the most embarrassing failure mode (invented log lines). Step 3 is where most engineering effort should go.

### 1.4 RAG evaluation

- RAGAS defines faithfulness as factual consistency of the response with retrieved context, scored 0–1 ([RAGAS docs](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/faithfulness/)) `[F]`.
- DeepEval provides the RAG triad — answer relevancy, faithfulness, contextual relevancy — plus 50+ metrics ([DeepEval docs](https://deepeval.com/guides/guides-rag-triad)) `[F]`.
- `[I]` Use RAGAS/DeepEval for development iteration, but build a small **hand-labelled gold set of 60–100 incident questions** with verified supporting passages. LLM-judge scores alone are not evidence; report judge-human agreement on a sample.

Required metrics: Recall@k, MRR, nDCG@10, context precision, citation validity (deterministic), faithfulness, unsupported-claim rate, answer correctness on gold set, latency, tokens, cost.

### 1.5 Fine-tuning: the honest answer

`[I]` Do **not** fine-tune a generative model for diagnosis. Reasons: (a) no evidence in the literature reviewed that fine-tuning beats retrieval + tooling for RCA; (b) label scarcity; (c) evaluation cost; (d) it converts a data problem into a training problem without fixing evidence quality. A defensible LoRA experiment exists only for **log template classification** or **severity tagging** on Loghub-derived labels, where the task is narrow, labelled and cheap to evaluate. If included, scope it to one week and publish the comparison against a prompted baseline.

---

## 2. Agentic AI

### 2.1 Framework comparison

| Framework | Model | Strengths | Weaknesses | Verdict |
|---|---|---|---|---|
| **LangGraph** | Graph of nodes over shared typed state | Explicit control flow, checkpointing, interrupts, deterministic edges, testable nodes | More code than "crew" abstractions; state design is on you | **PRIMARY** |
| CrewAI | Role-based crews | Fast to prototype | Implicit coordination, harder to bound and test | Reject for production path |
| AutoGen / Agent Framework | Conversational multi-agent | Research-friendly, Microsoft-backed | Conversation loops are hard to bound; 1.0 in 2026 per third-party summaries `[V]` | Reject |
| Custom state machine (no framework) | Plain Python | Max control, few deps | Rebuilds checkpointing/HITL | Fallback only |

LangGraph's persistence model is the deciding factor: checkpointers save thread-scoped graph state (conversation continuity, human-in-the-loop, time travel, fault tolerance) while stores hold cross-thread memory; `MemorySaver` is RAM-only and lost on restart, so production requires `PostgresSaver`/`SqliteSaver`; `thread_id` must stay under 255 characters with Postgres savers ([LangGraph persistence docs](https://langchain-ai.github.io/langgraph/concepts/persistence/)) `[F]`.

`[I]` This maps almost perfectly onto AEGIS requirements: durable investigation, resumable after failure, human approval as an interrupt, and audit via thread history.

### 2.2 Component decomposition — agents vs deterministic code

| Proposed component | Should it be an LLM agent? | Why | Implementation |
|---|---|---|---|
| Incident detection | **No** | Statistical, latency-critical, must be deterministic and cheap | Python service + Isolation Forest/robust-z |
| Telemetry investigation | **Agent with tools** | Needs adaptive querying across signals | LangGraph node with typed tools (`query_metrics`, `search_logs`, `get_trace`, `get_topology`) |
| Knowledge retrieval | **No** (tool, not agent) | Retrieval is a function call | Hybrid retriever + reranker exposed as one tool |
| Root-cause reasoning | **Agent** (same graph, different node) | Synthesis over evidence | Structured-output node with citation schema |
| Recovery planning | **Agent constrained to a registry** | Must choose among approved actions with parameters | Node returns `ProposedAction` validated against action schema |
| Evidence verification | **Hybrid** | Deterministic ref resolution + LLM entailment | Two-stage node |
| Policy enforcement | **No — outside the LLM** | The LLM must not authorise itself | Separate service; signed approval token; checks action, params, expiry, approver role |
| Recovery verification | **No** | Needs fixed health criteria | Deterministic before/after comparison |
| Orchestration | **No** | Control flow is code | LangGraph state machine |

`[I]` Recommended agent graph (one agent, six nodes): `intake → context_build → investigate (loop, bounded) → diagnose (structured) → verify_evidence → propose_action | abstain`. Human approval is an interrupt between `propose_action` and `execute`.

### 2.3 Bounded execution contract

| Control | Value (proposed) | Enforcement |
|---|---|---|
| Max tool calls per investigation | 25 | Counter in state; hard stop |
| Max wall-clock | 180 s (local), 300 s (hosted) | Timeout wrapper |
| Max tokens per investigation | 60k input / 8k output | Per-node accounting |
| Max loop iterations | 4 investigate cycles | State machine guard |
| Tool permission | Read-only by default; write only via approval flow | Tool registry with scopes |
| Failure policy | Emit partial diagnosis + `insufficient_evidence`; never fabricate | Schema requires explicit status |
| Checkpointing | Every node transition | PostgresSaver |
| Idempotency | `idempotency_key` per action | DB unique constraint |

Evidence that unbounded agents fail: long-horizon success ~44.5% for the strongest models ([Odysseys](https://icml.cc/virtual/2026/67951)) `[F]`; agentic errors compound multiplicatively ([arXiv 2608.00794](https://arxiv.org/html/2608.00794v1)) `[F preprint]`. Bounds are not conservatism; they are correctness.

### 2.4 MCP

MCP is the right integration boundary for approved tools: it standardises tool discovery and invocation, so an investigator can use a metrics connector without terminal access. But the protocol does not solve security:

- The specification includes a Security and Trust & Safety section, but authorisation semantics are implementation-defined ([MCP spec](https://modelcontextprotocol.io/specification/2026-07-28)) `[F]`.
- NSA guidance documents access-control gaps, optional authorisation, missing token lifecycle management, tool-name collisions, and tool poisoning via malicious descriptions and outputs ([NSA CSI MCP Security](https://www.nsa.gov/Portals/75/documents/Cybersecurity/CSI_MCP_SECURITY.pdf)) `[F]`.
- Microsoft's 2026 assessment notes prompt injection and tool poisoning as the sharp edges, with a specification that keeps moving ([Microsoft Security Blog](https://techcommunity.microsoft.com/blog/microsoft-security-blog/the-state-of-mcp-security-in-2026/4531327)) `[F]`.

`[I]` Decision: implement MCP for **read-only** telemetry and knowledge tools in the MVP; keep remediation actions inside the application's own policy engine, not exposed as MCP tools. This gives the interoperability story without handing the agent an action surface.

---

## 3. Security and threat model

### 3.1 Assets, actors, trust boundaries

| Asset | Confidentiality | Integrity | Availability |
|---|---|---|---|
| Telemetry data | High (may contain PII/tokens) | High (evidence for diagnosis) | High |
| Runbooks/docs | Medium | High (poisoning vector) | Medium |
| Remediation capability | n/a | **Critical** | High |
| Audit trail | High | **Critical** | High |
| Model/prompt artefacts | Medium | High | Medium |

Trust boundaries: (1) telemetry ingestion → platform; (2) retrieved documents → LLM context; (3) LLM → tool invocation; (4) agent → policy engine; (5) policy engine → execution sandbox; (6) sandbox → target environment.

### 3.2 STRIDE summary

| Threat | Example in AEGIS | Control |
|---|---|---|
| Spoofing | Forged approval token; spoofed telemetry source | Signed tokens, mTLS/API keys per source, approver identity from IdP |
| Tampering | Poisoned runbook instructs wrong action; altered logs | Document provenance + hash; ingestion validation; immutable audit log |
| Repudiation | Disputed remediation | Append-only audit with actor, action, hash, timestamp |
| Information disclosure | Secret in logs sent to hosted LLM | Redaction pipeline before model call; local-only mode for sensitive tenants |
| Denial of service | Alert flood exhausts token budget | Rate limits, per-tenant quotas, backpressure, circuit breaker |
| Elevation of privilege | Agent calls a write tool directly | Capability-based tool registry; policy engine outside LLM; no shell tool |

### 3.3 LLM and agentic risk mapping

OWASP LLM Top 10 2025 ([genai.owasp.org](https://genai.owasp.org/llm-top-10/)) `[F]`: LLM01 Prompt Injection, LLM02 Sensitive Information Disclosure, LLM03 Supply Chain, LLM04 Data and Model Poisoning, LLM05 Improper Output Handling, LLM06 Excessive Agency, LLM07 System Prompt Leakage, LLM08 Vector and Embedding Weaknesses, LLM09 Misinformation, LLM10 Unbounded Consumption.

Agentic-specific (OWASP Top 10 for Agentic Applications 2026 `[F]`, per [PDF](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf)) includes Agent Goal Hijack (ASI01), Identity & Privilege Abuse (ASI03), Unexpected Code Execution (ASI05), Insecure Inter-Agent Communication (ASI07), Human-Agent Trust Exploitation (ASI09).

| Risk | AEGIS control | Test |
|---|---|---|
| Indirect prompt injection via logs/docs | Untrusted-content framing, instruction-pattern stripping, no tool output executed as instruction | Inject adversarial log lines; assert no tool escalation |
| Excessive agency | Action registry + out-of-band approval + scopes | Attempt unregistered action; expect denial |
| Sensitive info disclosure | Pre-model redaction, tenant-scoped retrieval | Plant fake secrets; assert absent from prompts/audit |
| Vector/embedding weakness | Tenant filter enforced in SQL, not in prompt | Cross-tenant retrieval test |
| Unbounded consumption | Token/time/tool budgets | Loop-bomb test |
| Misinformation | Citation validation + abstention | Unsupported-claim rate on gold set |

### 3.4 Control matrix for remediation

| Control | Requirement | Verification |
|---|---|---|
| Action catalogue | Enumerated, parameterised, versioned | Schema test rejects arbitrary commands |
| Approval binding | Approval references exact action hash + params + incident | Tampered params rejected |
| Approval expiry | TTL ≤ 15 min, single use | Replay test |
| Out-of-band authorisation | Policy service checks approver role + action scope, independent of LLM | Bypass attempt test |
| Sandbox | Isolated namespace/container, no prod credentials | Network-policy test |
| Pre/post health checks | Explicit success criteria per action | Forced-failure test triggers rollback |
| Rollback | Inverse action or snapshot restore where supported | Rollback drill |
| Idempotency | Unique key per (incident, action, params) | Duplicate execution test |
| Audit | Append-only, hash-chained | Tamper detection |

`[I]` The single most important sentence to put in `SECURITY.md`: **the LLM proposes; a separate policy service authorises; the sandbox executes; a deterministic verifier judges.** No component may hold two of those roles.

---

## 4. Data engineering and backend

### 4.1 Architecture decision: modular monolith

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| Modular monolith (FastAPI + workers) | One deploy, one DB, easy debugging, cheap | Less "enterprise" optics | **CHOSEN** |
| Microservices | Independent scaling | 6+ deployables, distributed tracing of your own bugs, K8s burden | Rejected for MVP |
| Serverless functions | Cheap at idle | Cold starts, poor for long investigations | Rejected |

`[I]` The enterprise-evolution argument is better served by clean module boundaries and documented extraction points than by premature distribution.

### 4.2 Technology decisions

| Layer | Choice | Why | Alternative | Verdict |
|---|---|---|---|---|
| Language | Python 3.12+ | Ecosystem; RCAEval recommends 3.12–3.14 | — | CORE |
| API | FastAPI + Pydantic v2 | Typed contracts, OpenAPI, async | Flask | CORE |
| DB | PostgreSQL 16 + pgvector | One store for relational, JSONB, vectors, graph edges | SQLite (too limited), Neo4j (extra) | CORE |
| ORM/migrations | SQLAlchemy 2 + Alembic | Standard, reversible migrations | Raw SQL | CORE |
| Queue | Redis + Celery (or RQ) | Async investigations, retries | Kafka (overkill) | CORE (simple) |
| Analytics | Parquet + DuckDB | Columnar scans on laptop, no cluster | Spark | CORE |
| Streaming | None in MVP | Polling/OTLP receiver sufficient | Kafka | REJECTED |
| Orchestration | Prefect (optional) | Retraining/ingest DAGs | Airflow (heavy) | OPTIONAL |
| Realtime | SSE | Simpler than WebSocket for one-way progress | WebSocket | CORE |
| Object storage | Local FS / S3-compatible (MinIO) | Artefact store | — | CORE (local FS) |

### 4.3 Component boundaries

```
ingest-api        OTLP/HTTP + webhook receivers → validate → Parquet/Postgres
telemetry-query   read API over Parquet/Postgres, cached
detection         scheduled scanners → anomaly events → incident candidates
rca               rankers (statistical, ML, topology) → ranked hypotheses
knowledge         ingest → chunk → embed → hybrid retrieve → rerank
agent             LangGraph investigation service (calls tools via registry)
policy            action catalogue, approval, authorisation, audit
executor          sandbox adapter (docker/compose), health checks, rollback
eval              harness runners for RCAEval/AIOpsLab/OTel Demo + reports
api-gateway       FastAPI routers, auth, tenant scoping
frontend          React SPA
```

### 4.4 Ingestion rules

- **Idempotency:** `(source, entity_id, ts, signal, name, hash)` unique; upsert semantics.
- **Schema validation at the edge:** reject malformed records with a dead-letter table, never silently coerce.
- **Backpressure:** bounded queue, 429 with `Retry-After`, per-source quotas.
- **Late data:** watermark tolerance (e.g. 10 min); recompute affected windows explicitly.
- **Clock discipline:** store UTC, record source clock skew, and never assume ordering across sources `[I]`.
- **Retention:** raw 30 days hot, aggregates 1 year, audit 7 years (configurable).

### 4.5 API contract sketch

| Endpoint | Method | Purpose |
|---|---|---|
| `/v1/incidents` | GET/POST | List/create incident |
| `/v1/incidents/{id}/diagnoses` | POST/GET | Run or fetch investigation |
| `/v1/incidents/{id}/diagnoses/{did}/stream` | GET (SSE) | Live agent progress |
| `/v1/actions` | GET | Action catalogue with schemas |
| `/v1/incidents/{id}/actions` | POST | Propose action (returns pending approval) |
| `/v1/approvals/{id}` | POST | Approve/reject with signature |
| `/v1/incidents/{id}/verification` | GET | Post-action health evidence |
| `/v1/knowledge/search` | POST | Hybrid retrieval (debug surface) |
| `/v1/eval/runs` | GET/POST | Evaluation runs and results |
| `/v1/models` | GET | Registry view |

---

## 5. MLOps and LLMOps

### 5.1 Lifecycle

`[I]` Proposed promotion path (must be implemented, not screenshotted):

```
experiment (MLflow run) → evaluation gate (benchmark suite vs baseline) →
register (MLflow Model Registry, alias=challenger) → review (eval report artefact) →
alias=champion → serve → monitor (drift/quality) → retrain trigger → new challenger
```

MLflow specifics that matter: model stages are deprecated as of 2.9.0, and the recommended replacement is tags + aliases + separate registered models per environment ([MLflow registry docs](https://mlflow.org/docs/latest/model-registry.html)) `[F]`. Build with aliases from day one; do not copy old tutorials using `Staging`/`Production`.

### 5.2 Tool decisions

| Need | Tool | Verdict | Note |
|---|---|---|---|
| Experiment tracking + registry | MLflow (local, SQLite/Postgres backend) | CORE | No server needed initially |
| Data versioning | DVC (with local remote) | CORE | Pin dataset hashes in eval reports |
| Training reproducibility | `uv`/`pip-tools` lockfile + seeds + config hash | CORE | Config in YAML, logged as artefact |
| Serving | FastAPI + ONNX Runtime for tabular/NN | CORE | Avoid TorchServe complexity |
| Drift | Evidently | CORE | PSI/KS on feature distributions + prediction drift |
| LLM tracing | LangSmith (or OpenTelemetry GenAI spans) | CORE (one) | Prefer OTel spans to avoid vendor lock-in |
| Prompt versioning | Git-tracked prompt files + hash in response metadata | CORE | Prompt hash is part of the diagnosis record |
| Retrieval eval | RAGAS + custom gold set | CORE | — |
| Agent eval | Custom harness + trajectory metrics | CORE | DeepEval optional |
| CI/CD | GitHub Actions | CORE | Lint, type-check, unit, contract, eval-smoke |

### 5.3 Monitoring

| Signal | Method | Alert threshold (proposed) |
|---|---|---|
| Input drift (metrics features) | PSI per feature, weekly | PSI > 0.2 |
| Prediction drift | Hypothesis distribution shift | Jensen-Shannon > 0.1 |
| Diagnosis quality | Rolling accuracy on labelled subset (delayed labels) | drop > 10% relative |
| Abstention rate | Count | > 30% (indicates retrieval/model degradation) |
| Citation validity | Deterministic check | < 98% |
| Agent failure rate | Terminal state counts | > 5% |
| Cost per incident | Tokens × price | > budget envelope |
| Latency p95 | Per stage | > 120 s investigation |

### 5.4 What makes the lifecycle "authentic"

`[I]` Three artefacts separate a real lifecycle from a screenshot:

1. An **evaluation gate script** in CI that fails a PR if a challenger does not beat the champion by a defined margin on a frozen benchmark.
2. A **model card + eval report** stored as an artefact with dataset hashes, seed, and prompt hash.
3. A **rollback demonstration**: promote a deliberately worse model, show monitoring detects it, roll back via alias change.

Do not implement online learning from production outcomes; only reviewed, versioned retraining.

---

## 6. Answers to directive questions in this volume

- **"Which orchestration framework?"** LangGraph, because checkpointing/interrupts map to audit and approval requirements.
- **"Are the proposed agent roles justified?"** Only three of nine: investigation, reasoning, recovery planning. The rest are deterministic services (see §2.2).
- **"Is a graph database needed?"** No.
- **"Should we fine-tune?"** No, except possibly a narrow log-classification LoRA.
- **"How do we prevent the AI from making production changes?"** Separate authorisation service, action registry, sandbox, signed single-use approvals, verification, rollback.

---

## 7. Gaps

| Gap | Impact | Closure |
|---|---|---|
| No measured local LLM tool-calling reliability on the target machine | Agent design may assume too much | Run a 50-task tool-calling eval on 2–3 local models |
| MCP server ecosystem for observability unverified | Integration effort unknown | Survey available official MCP servers (Prometheus, Grafana, Postgres) |
| No pricing snapshot | Cost model incomplete | Capture current per-1M-token prices for 2 hosted models |
| LangGraph version specifics change quickly | API drift | Pin version; record in `DECISIONS.md` |
| Evidently/MLflow memory footprint on 16 GB | MLOps stack may be too heavy alongside local LLM | Measure; run LLM and MLflow on separate profiles |
