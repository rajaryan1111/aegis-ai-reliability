# AEGIS Research Foundation — Volume 6
## Verification Pass, Benchmark Internals, 2026 Production Practice, Cost Model, and Errata

**Research date:** 6 December 2026 (second pass)
**Purpose:** Close the `[U]` items from Volumes 1–5, correct anything the primary sources contradict, and extend into production practice and cost evidence that the first pass treated as inference.
**Evidence convention:** `[F]` documented fact · `[V]` vendor claim · `[I]` inference · `[U]` unverified.

---

## 1. Verification results

### 1.1 What was confirmed

| Item | Previous status | Now | Source |
|---|---|---|---|
| AIOpsLab licence | `[U]` | **MIT**, © Microsoft | [repo](https://github.com/microsoft/AIOpsLab) |
| AIOpsLab prerequisites | `[U]` | Python ≥ 3.11, Helm, Poetry/pip; `kind` for local cluster with separate x86 and ARM configs | [repo](https://github.com/microsoft/AIOpsLab) |
| RCAEval licence | `[U]` | **MIT** (third-party baselines differ) | [LICENSE](https://raw.githubusercontent.com/phamquiluan/RCAEval/main/LICENSE) |
| Loghub licence | `[U]` | Custom terms: free for research/academic use, cite the ISSRE'23 paper, include the notice in copies, refer to the repo for distribution. **Not an OSI licence** | [LICENSE](https://raw.githubusercontent.com/logpai/loghub/master/LICENSE) |
| MCP authorisation | `[U]` | The 2026-07-28 revision defines transport-level authorisation enabling clients to act on behalf of resource owners | [spec](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/index) |

### 1.2 What was corrected

**Correction 1 — OpenRCA is not runnable on a 16 GB laptop.** The repo recommends **at least 80 GB storage and 32 GB memory**, because the telemetry is large and the RCA agent performs extensive in-memory operations; each diagnosis container is capped at 2 CPUs / 8 GiB / 64 processes with Docker Engine 25+ ([OpenRCA repo](https://github.com/microsoft/OpenRCA)) `[F]`.

Consequence: OpenRCA moves from "offline benchmark candidate" to **excluded for the MVP**. It remains usable as a *citation* and as an optional run on a rented 32 GB machine, but it cannot be part of the local evaluation loop. This changes Volume 2 §7.1 and Volume 5 §3.

**Correction 2 — the OpenRCA numbers in Volume 1 need separating.** The ICLR 2025 paper reports **fully correct accuracy between 2.69% and 11.34%**, with partial accuracy between 6.40% and 24.18% ([ICLR 2025 paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf)) `[F]`. The 46.4% figure cited in Volume 1 comes from the **OpenRCA 2.0 leaderboard**, a different task formulation with a different scoring harness ([site](https://microsoft.github.io/OpenRCA/)) `[F]`.

Both are true; they are not comparable. The honest summary is: *pre-2026 agents solved roughly one in ten OpenRCA cases; 2026 harnesses with deep-research loops report ~46% exact accuracy on a re-specified task.*

**Correction 3 — the graph negative result is a Zenodo preprint, not a peer-reviewed paper.** arXiv 2609.27069 carries the comment "preprint published at Zenodo, DOI 10.5281/zenodo.22832168", submitted 22 September 2026, single author ([abs page](https://arxiv.org/abs/2609.27069)) `[F]`.

This does not weaken the finding, but it changes how it should be cited: "a 2026 preprint reports…", not "research shows…". It also raises the value of replicating it, which now becomes a cheap, high-credibility contribution.

**Correction 4 — RCAEval has a documented schema defect.** The same study reports "a non-uniform column schema that silently zeroes telemetry for most RE1 cases", and that BARO (RCAEval's own reference baseline) reaches aggregate accuracy within 0.004 of a simple heuristic on the one system with a clean schema `[F]`.

Consequence: any AEGIS numbers on RE1 must first validate per-case telemetry non-nullity, or they will silently measure zeros. This is now a Phase 2 acceptance test.

**Correction 5 — 2026 hosted pricing is materially lower than the placeholder used in Volume 4.** Current OpenAI standard pricing per 1M tokens: `gpt-6.2-astra` $8 in / $40 out, `gpt-6.2-sol` $2 / $10, `gpt-6.1-terra` $1 / $5, `gpt-6-luna` $0.10 / $0.50 ([OpenAI pricing](https://platform.openai.com/docs/pricing.md)) `[F]`.

Volume 4 assumed ~$3/$15 — close to `gpt-6.2-sol`, so the cost model was not wrong, but the option space is wider than assumed and a cheap tier exists at one-fortieth the flagship output price.

**Correction 6 — "the agent appends 20 problems" assumptions about AIOpsLab scope.** The benchmark contains **100 problems**, of which the paper evaluates **48 representative problems** ([MLSys 2025](https://proceedings.mlsys.org/paper_files/paper/2025/file/d1f9e4a9f109b6e8b75ed362736f22ec-Paper-Conference.pdf)) `[F]`. Volume 2 implied a smaller, loosely-specified set.

### 1.3 Still unverified

| Item | Why it stays open | Cheapest closure |
|---|---|---|
| OpenRCA `LICENSE` type | Page has the file but does not name the licence | Open the raw file |
| OTel Demo code licence | Docs are CC BY 4.0; code licence not read | Read repo LICENSE |
| OTel Demo hardware floor | The requirements page has a "System Requirements" heading and no content | Measure a local run |
| Datadog AI credit rates | Docs point to a credits page without rates | Read the credits page |
| Published version of arXiv 2609.27069 | Zenodo DOI only | Check Zenodo record status |
| Anthropic per-token prices | Pricing page exists but table not extracted | Read the table |

---

## 2. Benchmark internals: what the numbers actually mean

### 2.1 Four benchmarks, four different questions

| Benchmark | Question it answers | Scale | Best reported result | Comparability |
|---|---|---|---|---|
| **OpenRCA (ICLR 2025)** | Can an LLM, given code-driven data access, name component + time + reason? | 335 cases, 3 systems, 68.5 GB, 523M telemetry lines | 11.34% fully correct (Claude 3.5 Sonnet + RCA-agent); 24.18% partial (Gemini 1.5 Pro, balanced sampling) | Low — task requires all elements to match |
| **OpenRCA 2.0** | Same, re-specified with SLI filtering and causal step annotations | 500 instances | 46.4% accuracy, 88.8% any-hit (Claude Opus 5 + DeepResearch) | Low vs 1.0; own harness |
| **AIOpsLab (MLSys 2025)** | Can an agent detect, localise, diagnose and mitigate in a live cloud? | 100 problems, 48 evaluated | FLASH 59.32% overall; detection 100%, localisation 61.54% top-3, RCA 45.45% (REACT), mitigation 54.55% (FLASH) | High — same environment, same problems |
| **RCAEval** | Which method best ranks the root-cause service/indicator offline? | 735 cases, 9 datasets, 15 baselines | Method-dependent; avg metrics near 0.86–0.91 Avg@5 for learned arms on RE1, near ceiling on RE2 | High within benchmark, but see schema/prior caveats |
| **Fault-injection benchmark (ACM 2026)** | Can SOTA localise to code level? | 1,430 cases from 9,152 injections, 25 fault types, 6 categories | 11 SOTA models average **Top@1 0.21**, best **0.37**; rule-based methods comparable or better on four public benchmarks | High; hardest and most recent |

`[F]` for all figures, each from its cited source. `[I]` The pattern across all five: **task specification dominates the score**. A 4× difference between OpenRCA 1.0 and 2.0 is a specification difference, not a capability difference.

### 2.2 Why the AIOpsLab numbers matter more than they look

FLASH reaches **100% detection** but only **54.55% mitigation** and 36.36% RCA. GPT-3.5 with a shell gets **0% mitigation** and 23.07% detection. Two no-fault detection problems exist, and **only GPT-4-W-SHELL correctly identified normal execution** — every other agent produced false positives `[F]`.

Three implications:

1. **Mitigation is the weakest link**, which is exactly where AEGIS's sandbox-and-verify design adds value.
2. **False positives on healthy systems are the default failure mode**, so a "no incident" class is mandatory in AEGIS's evaluation.
3. **More tokens ≠ better**: REACT averaged 16,941 tokens at 55.93% accuracy; FLASH averaged 6,484 at 59.32% `[F]`. Cost-aware routing is empirically justified, not just economical.

### 2.3 Revised acceptance thresholds

Volume 4's targets were set before these numbers were available. Revised, with justification:

| Metric | Old target | Revised target | Why |
|---|---|---|---|
| End-to-end diagnosis accuracy | ≥ 50% | **≥ 2× the strongest non-LLM baseline on the same split, and ≥ 25% absolute** | 50% is above what AIOpsLab's best agent achieves on RCA (45.45%) and far above the 2026 fault-injection benchmark (0.37 top-1) |
| Localisation top-3 | not set | **≥ 60%** | Matches AIOpsLab agent range (61–69%) |
| Detection F1 | ≥ 0.70 | **≥ 0.70 event-wise, plus ≤ 2 false alarms/service/day** | The false-alarm clause is the real constraint (see GPT-4-W-SHELL result) |
| Mitigation success | not set | **≥ 50% on the injected-fault set, 100% on the curated action set** | AIOpsLab best is 54.55% |
| Abstention precision | ≥ 0.8 | unchanged | Still the credibility metric |

`[I]` Publishing these as "proposed targets calibrated against published agent performance" is far stronger than inventing aspirational numbers.

---

## 3. 2026 production practice: what shipped systems look like

### 3.1 Microsoft Azure SRE Agent — the largest public deployment

Reported for August 2026: **more than 2,500 engineering teams**, **more than 5,400 agents in production**, **1.47 million incidents processed**, **221,000 mitigated autonomously**, **1.25 million enriched for engineers**, **median alert-to-mitigation 4 minutes**, **97.9% of agent work running autonomously**, **~1 million developer hours saved** ([case study](https://case-studies.ai/use-cases/process-automation/PA-095-cloud-incident-mitigation-agents-microsoft/)) `[V]`.

Architecture details worth copying:

- Sandboxed filesystem containing code, runbooks, query schemas and **Markdown memory files**.
- Reads source code **at the incident's commit**, including diffs.
- Uses a **code interpreter** for metric analysis, Azure CLI/`kubectl` for resources, and can open PRs.
- **Context hooks** for connected systems, repository trees, memory indexes and resource topology; context pruning and auto-compact for long investigations.
- **Review mode vs Autonomous mode**, with managed identity and Azure RBAC scoping, plus tool policies that allow / ask / deny per command.
- Teams start in Review, watch for weeks, then promote specific well-understood scenarios.

`[I]` Two transferable lessons: (a) the **memory file** pattern (Markdown, human-readable, versioned) is cheaper and more debuggable than a vector store for operational knowledge; (b) **per-scenario autonomy promotion** is the governance model that actually gets adopted, and it maps directly onto AEGIS's action catalogue.

### 3.2 PayPal — supervisor with seven specialised agents

Supervisor plus Incident Detection, Data Collector, Service Analyst, Change Analyst, Mitigator, Reporting and Communications agents; parallel execution; persistent memory across on-call rotations. Tools are unified behind **"SRE MCP tools"** over BigQuery, internal logging (CAL), ServiceNow, Splunk and Datadog. Built on Vertex AI and Google's ADK; Gemini 1.5 Pro in production; Vertex Model Garden (200+ models) for evaluation; evaluation on accuracy, hallucination rate, latency and cost; model swaps without code changes ([ZenML LLMOps database](https://www.zenml.io/llmops-database/autonomous-sre-agent-system-for-large-scale-incident-management)) `[V]`.

Reported: PoC to production in 2–3 weeks, 60–70% less development time and 40–50% less code with ADK `[V]`.

`[I]` The MCP-as-unified-tool-layer pattern is the strongest argument for using MCP in AEGIS, and it is the same conclusion Volume 3 reached independently. The seven-agent decomposition, however, is a large-org choice with a dedicated platform team; a solo project should not copy it.

### 3.3 PagerDuty engineering — the most directly copyable design

Their SRE agent uses a **supervisor that formulates candidate root causes and spawns one sub-agent per hypothesis**, each with a focused context subset, reporting evidence for and against. The supervisor processes results **as they arrive** (parallel fan-out, concurrent fan-in), can dispatch more work, and lets engineers inject hypotheses mid-run or cancel ([PagerDuty engineering](https://www.pagerduty.com/eng/inside-pagerdutys-sre-agent-how-we-built-deep-incident-investigation/)) `[V]`.

Implementation specifics disclosed:

- LangGraph **interrupt-and-resume** graph: pause at a checkpoint, resume on event, with a lock preventing double-resume.
- A **two-level priority queue**: user input priority 0, sub-agent results priority 1.
- `task_id === thread_id`, and sub-agent completion events carry `parent_task_id` so the correct graph thread resumes without a lookup table.
- Lifecycle states `working → completed | failed | canceled`, inspired by A2A.

`[I]` This validates the Volume 3 design and sharpens it: AEGIS should adopt the **hypothesis-per-subagent** structure rather than one generic investigate loop, because it produces naturally attributable evidence and bounded context per branch. The `task_id == thread_id` trick is worth copying verbatim.

### 3.4 Datadog — autonomy with guardrails and metering

Bits AI now includes **Autonomous Ops**: assign Bits as first on-call responder for a scope; it triages, investigates, recommends, "can take remediation actions within defined guardrails, and verifies resolution". Administration covers integrations, guardrails, action history, credit usage and rate limits; Bits Chat is bounded by the user's Datadog role ([Datadog docs](https://docs.datadoghq.com/bits_ai/)) `[V]`.

`[I]` Datadog and Microsoft converged on the same control set: **scoped autonomy + guardrails + action history + role-bounded access**. That is now the de facto standard AEGIS should match, and it is a strong slide for an interview.

### 3.5 Elasticsearch Guardian — rule-first cost architecture

A production-style agent reported as 4,589 lines: five monitoring layers, where **layers −1 to 2 are rule-based at 30–60 s intervals with zero LLM cost and handle ~95% of monitoring cycles**; the AI loop runs every 5 minutes or on CRITICAL, with **≈360K tokens per run**, up to **20 iterations and a 150,000-token budget** ([arXiv 2604.03933](https://arxiv.org/html/2604.03933v1)) `[F preprint]`.

`[I]` This is the single most useful cost pattern in the research: a deterministic cascade that escalates to an LLM only when rules are inconclusive. AEGIS should adopt it explicitly and measure the escalation rate — that number, not raw accuracy, is what makes the economics work.

---

## 4. Agent failure taxonomy and derived design rules

A longitudinal study of a production agent runtime (≈40 scheduled jobs, 8 LLM providers, a tool-governance proxy) catalogues **silent failures** that produced no error but wrong outcomes ([arXiv 2606.14589](https://arxiv.org/html/2606.14589)) `[F preprint]`:

| Category | Count | Mechanism |
|---|---|---|
| A. Environment/platform quirks | 1 incident + 6 sub-events | Development-permissive vs production-strict differences; a `pipefail` + BSD `awk` interaction silently killed a monitoring script for 7 days |
| B. Design-assumption mismatches | 4 | Pipeline consistent with a false assumption; a **positional** LLM-output parser (`lines[i+1]`) shifted fields when a line was omitted |
| C. Error swallowing and dilution | 5 | Checks that raised exceptions were counted as absent; 67 checks executed `exec("")` and passed vacuously for months; layered error wrapping hid a quota exhaustion |

Derived rules for AEGIS (add to `AGENTS.md`):

1. **Never parse LLM output positionally.** Use keyed/schema-validated output (JSON schema, Pydantic), with explicit failure on missing keys.
2. **A test that executes nothing must fail.** Assert non-empty execution in policy and verification tests.
3. **Count exceptions separately from failures.** An `error` status is not a pass.
4. **Validate on the target environment**, not the dev container — relevant for the Docker/Linux-vs-macOS split.
5. **Health checks must assert a positive signal**, not the absence of a negative one.
6. **Instrument the agent's own pipeline** with the same rigour as the target system (this is why AEGIS traces itself).

---

## 5. Cost model with real prices

### 5.1 Token prices (standard, per 1M tokens)

| Model tier | Input | Output | Relative output cost |
|---|---|---|---|
| `gpt-6.2-astra` | $8.00 | $40.00 | 80× |
| `gpt-6.2-sol` | $2.00 | $10.00 | 20× |
| `gpt-6.1-terra` | $1.00 | $5.00 | 10× |
| `gpt-6-luna` | $0.10 | $0.50 | 1× |

Source: [OpenAI pricing](https://platform.openai.com/docs/pricing.md) `[F]`.

### 5.2 Per-incident cost under three routing policies

Assumption `[I]`: an investigation consumes 40K input / 3K output across ~8 model calls; extraction and entailment calls are 60% of input volume.

| Policy | Effective input/output | Cost per incident |
|---|---|---|
| All-flagship (`astra`) | 40K / 3K | $0.32 + $0.12 = **$0.44** |
| Tiered (sol for reasoning, luna for extraction) | 16K sol + 24K luna / 3K sol | $0.032 + $0.0024 + $0.03 = **$0.064** |
| Cheap-only (`luna`) | 40K / 3K | $0.004 + $0.0015 = **$0.006** |

### 5.3 Evaluation sweep

| Scenario | Volume | Cost at tiered pricing |
|---|---|---|
| 150 incidents × 3 LLM arms | 450 investigations | ~$29 |
| 735 incidents × 3 LLM arms | 2,205 investigations | ~$141 |
| Full 6-arm sweep, 735 incidents | 2,205 LLM + 2,205 classical | ~$141 + compute |

`[I]` This changes the Volume 4 conclusion: the LLM evaluation sweep is **affordable** (~$140), not the dominant cost. The real constraint is wall-clock time and local compute for the classical/deep arms. Budget accordingly: money is not the bottleneck; GPU-hours and your evenings are.

### 5.4 Why the tiered policy is defensible

Microsoft's own numbers show more tokens did not buy accuracy in AIOpsLab (REACT 16.9K tokens, 55.93% vs FLASH 6.5K tokens, 59.32%) `[F]`. The Guardian agent caps the AI loop at 20 iterations/150K tokens `[F]`. Tiered routing with a token ceiling is therefore evidence-based, not merely frugal.

---

## 6. Hosting economics (verified)

| Platform | Free allowance | Binding limit | Verdict for AEGIS demo |
|---|---|---|---|
| **Render** | Web services, Postgres, Key Value; 750 instance hours/month; 512 MB RAM; sleeps after 15 min | 512 MB cannot host FastAPI + Postgres client + embeddings | Static replay or paid small instance |
| **Neon** | 100 projects, 10 branches each, 100 CU-hours/month per project, 1 GB storage per project, up to 2 CU (8 GB RAM) ([FAQ](https://neon.com/faqs/free-plan-limits-and-quotas)) `[F]` | Storage 1 GB; compute hours | **Best free Postgres** for the demo |
| **Fly.io** | $1 credit without a card, $5/month usage with a card ([docs](https://docs.fly.io/about/free-plan)) `[F]` | Small machines ~$2–3/month at 256–512 MB | Viable for a thin API at low cost |

`[I]` Recommended public architecture: **Neon (Postgres + pgvector) + Fly small machine (FastAPI) + static React on any CDN**, with the full local stack documented for reviewers. That is cheaper and more reliable than Render's free tier and avoids the sleep problem.

---

## 7. Security: protocol detail and the full agentic risk list

### 7.1 MCP authorisation

The 2026-07-28 revision specifies transport-level authorisation so MCP clients can make requests to restricted servers **on behalf of resource owners** ([MCP authorisation](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/index)) `[F]`. NSA's analysis remains the practical caveat: session-to-identity binding is left to implementers, RBAC is not expressible at instantiation, token lifecycle is not mandated, and tool poisoning via descriptions/outputs is a live risk ([NSA CSI](https://www.nsa.gov/Portals/75/documents/Cybersecurity/CSI_MCP_SECURITY.pdf)) `[F]`.

`[I]` Therefore: use MCP for read-only tools with OAuth-scoped tokens minted per investigation, short TTL, and audience restriction to the specific server. Do not reuse a long-lived token across servers.

### 7.2 OWASP agentic risks mapped to AEGIS controls

Full list ([OWASP via DeepEval](https://deepeval.com/docs/frameworks-owasp-top-10-for-agentic-applications)) `[F]`:

| ID | Risk | AEGIS control | Test |
|---|---|---|---|
| ASI01 | Agent Goal Hijack | Untrusted-content framing; instruction-pattern stripping; goal restated from signed incident record | Adversarial log lines cannot change the diagnosis objective |
| ASI02 | Tool Misuse & Exploitation | Typed tool schemas, argument allowlists, per-tool scopes | Malformed/oversized args rejected |
| ASI03 | Agent Identity & Privilege Abuse | Per-investigation scoped tokens; no standing credentials in agent runtime | Token replay across incidents fails |
| ASI04 | Agentic Supply Chain Compromise | Pinned model versions, image digests, SBOM, no dynamic tool loading | Tool registry hash mismatch blocks startup |
| ASI05 | Unexpected Code Execution | No shell tool; code interpreter sandboxed and network-denied | Attempted exec is impossible, not merely blocked |
| ASI06 | Memory & Context Poisoning | Memory writes require review; provenance on every memory entry; poison canary tests | Injected memory entry is quarantined |
| ASI07 | Insecure Inter-Agent Communication | Sub-agent results are typed, signed by task_id, and validated | Forged sub-agent result rejected |
| ASI08 | Cascading Agent Failures | Bounded fan-out, circuit breaker, per-branch budgets | One failing branch cannot exhaust the run |
| ASI09 | Human-Agent Trust Exploitation | Confidence + evidence always shown; approval modal shows blast radius and cannot be pre-checked | UI test: no default-approved action |
| ASI10 | Rogue Agents | Kill switch, max runtime, no self-modification, autonomy promoted per scenario | Run terminates at budget with audit trail |

`[I]` This table is a publishable artefact. Most portfolios claim "secure agents"; a ten-row mapping with a test per row is verifiable.

### 7.3 Evaluating the evaluator

LLM-as-judge is not a measurement instrument by default. 2026 work documents reliability and bias problems at scale: "The Coin Flip Judge?" examines reliability and bias ([ACL GroundLM 2026](https://aclanthology.org/2026.groundlm-1.64/)) `[F]`; a large systematic evaluation is titled "Reliability without Validity" ([arXiv 2606.19544](https://arxiv.org/html/2606.19544v1)) `[F preprint]`; capability-dependent judge biases and multi-judge ensembles are studied at NeurIPS 2026 ([abstract](https://neurips.cc/virtual/2026/loc/sydney/178218)) `[F]`.

Protocol for AEGIS `[I]`:

1. Human-label a stratified 60–100 sample; report Cohen's κ between judge and human.
2. Use ≥ 2 judges from different families; report disagreement rate.
3. Never report a judge-only score without the human-anchored calibration.
4. Prefer deterministic checks (citation resolvability, schema validity) over judges wherever possible.

RAG evaluation has its own documented failure modes: a systematic taxonomy of RAG failure modes ([ACL TrustNLP 2026](https://aclanthology.org/2026.trustnlp-main.27.pdf)) `[F]` and evidence that RAG effectiveness degrades on realistic heterogeneous retrieval scenarios ([ACL Findings 2026](https://aclanthology.org/2026.findings-acl.849/)) `[F]`. `[I]` Hence the gold-set requirement in Volume 3 §1.4 stands; generic RAG benchmarks would overstate AEGIS's retrieval quality on runbooks.

---

## 8. Extended literature additions

| Work | Contribution | AEGIS use |
|---|---|---|
| **A Survey of AIOps in the Era of LLMs** (ACM, Sep 2025; 183 papers, 2020–2024) | Taxonomy of failure data, tasks, methods, evaluation ([DOI](https://dl.acm.org/doi/10.1145/3746635), [arXiv](https://arxiv.org/abs/2507.12472)) `[F]` | Related-work backbone; justifies the task decomposition |
| **Fault-injection RCA benchmark** (ACM 2026) | 1,430 cases, hierarchical labels to code level; SOTA top-1 avg 0.21, best 0.37; rule-based methods competitive ([DOI](https://dl.acm.org/doi/10.1145/3797100)) `[F]` | Strong argument for baselines-first; possible Phase-2 benchmark |
| **Silent failures in a production LLM agent** | Failure taxonomy and mitigations ([arXiv 2606.14589](https://arxiv.org/html/2606.14589)) `[F preprint]` | §4 design rules |
| **ES Guardian Agent** | Rule-first cascade; 95% of cycles at zero LLM cost ([arXiv 2604.03933](https://arxiv.org/html/2604.03933v1)) `[F preprint]` | Cost architecture |
| **PagerDuty SRE agent engineering** | Supervisor + hypothesis sub-agents; interrupt/resume; priority queues ([blog](https://www.pagerduty.com/eng/inside-pagerdutys-sre-agent-how-we-built-deep-incident-investigation/)) `[V]` | Agent topology |
| **PayPal SRE agents** | MCP tool layer; model-swappable evaluation ([ZenML](https://www.zenml.io/llmops-database/autonomous-sre-agent-system-for-large-scale-incident-management)) `[V]` | MCP justification |
| **Microsoft Azure SRE Agent** | Autonomy gradient; memory files; RBAC-scoped tools ([case study](https://case-studies.ai/use-cases/process-automation/PA-095-cloud-incident-mitigation-agents-microsoft/)) `[V]` | Governance model |
| **LLM-judge reliability studies** | Judge bias, multi-judge ensembles | §7.3 protocol |

---

## 9. Errata against Volumes 1–5

| Volume / section | Original | Corrected |
|---|---|---|
| V1 §1.1 | "best listed configuration reaches 46.4% exact accuracy on OpenRCA 2.0" used as the headline RCA fact | Keep, but add the ICLR 2025 figure (3.88–11.34% fully correct) to show specification sensitivity |
| V2 §7.1 | OpenRCA listed as a usable offline benchmark | **Excluded for MVP** — requires 32 GB RAM / 80 GB storage |
| V2 §5.1 | Graph result cited as research finding | Cite as **preprint** (Zenodo DOI 10.5281/zenodo.22832168), single author, Sept 2026 |
| V2 §7.1 | RCAEval assumed schema-consistent | Add mandatory per-case telemetry non-null validation |
| V3 §2.2 | Single investigate loop | Prefer **hypothesis-per-sub-agent** with supervisor, per PagerDuty |
| V4 §4.4 | Diagnosis target ≥ 50% | Revise to ≥ 2× strongest baseline and ≥ 25% absolute; add localisation top-3 ≥ 60%, mitigation ≥ 50% |
| V4 §7.3 | Pricing placeholder $3/$15 | Replace with verified tiers ($8/$40, $2/$10, $1/$5, $0.10/$0.50); per-incident $0.006–$0.44 |
| V4 §2.2 | Render free tier considered for API | **Neon + Fly** preferred; Render free insufficient at 512 MB |
| V3 §3.3 | OWASP agentic list partially cited (5 of 10) | Full ASI01–ASI10 mapping in §7.2 |
| V5 §3 Phase 2 | No benchmark schema validation step | Add "RE1 telemetry non-null assertion" as acceptance test |
| V5 §3 Phase 6 | Generic agent build | Add hypothesis-subagent fan-out and priority queue |

---

## 10. What this second pass changes strategically

1. **OpenRCA is out of the local loop.** RCAEval (MIT, laptop-feasible) plus own injections are the entire offline story. This simplifies the plan and removes a 68 GB dependency.
2. **The benchmark landscape is harsher than Volume 1 implied.** 0.21 average top-1 across 11 SOTA models on the newest fault-injection benchmark means "we beat baselines by a modest, honestly-reported margin" is the realistic claim.
3. **Production practice converges on four patterns**: rule-first cascade, supervisor-with-hypothesis-branches, scoped autonomy promoted per scenario, and MCP as the tool boundary. AEGIS should adopt all four — they are now evidence-backed, not opinions.
4. **Cost is not the constraint.** At tiered pricing an incident costs cents and a full sweep costs ~$140. Time and local compute are the constraints.
5. **The judge problem is real.** Any evaluation without human-anchored calibration is not evidence.

---

## 11. Remaining gaps after the second pass

| Gap | Impact | Closure |
|---|---|---|
| OTel Demo hardware footprint still unmeasured | Local stack sizing unknown | Run and measure RSS |
| OpenRCA `LICENSE` content | Only matters if Phase 2 uses it | Read raw file |
| No Anthropic/Google price table extracted | Cost model is single-vendor | Capture at model-selection time |
| Fault-injection benchmark (1,430 cases) access terms | Potential superior benchmark | Check availability |
| No replication yet of the graph result | Load-bearing claim remains unverified locally | Phase 4 task |
| PayPal/Microsoft/Datadog figures are vendor-reported | Inflate expectations if quoted as independent | Label `[V]` in any public write-up |
| Local model tool-calling reliability still unmeasured | Agent model choice unresolved | 50-task eval in Phase 1 |
