# AEGIS Research Foundation — Volume 1
## Problem Validation, Industry Analysis, Competitor Landscape, Differentiation

**Research date:** 6 December 2026
**Status:** Complete for the areas listed; see `00-README.md` for volume map and open gaps.
**Evidence convention:** `[F]` documented fact from a cited source · `[V]` vendor/marketing claim · `[I]` inference or engineering judgement · `[U]` unverified, must be checked.

---

## 1. Executive summary

### 1.1 What the evidence actually supports

AEGIS proposes an "AI reliability intelligence platform": telemetry ingestion, anomaly detection, root-cause ranking, evidence-grounded investigation with LLM/agentic tooling, RAG over runbooks, human-approved sandboxed remediation, independent verification, and auditable history. The research below tests each of those claims against published systems, benchmarks, and vendor capabilities.

Three conclusions hold up under scrutiny:

1. **The problem is real and measurable.** Uptime Institute's 2025 analysis reports that 53% of operators had an impactful outage in the previous three years, that IT/network faults caused 23% of impactful outages in 2024, and that software/configuration error is the most common cause of third-party-provider outages ([Uptime Institute, Annual Outage Analysis 2025](https://datacenter.uptimeinstitute.com/rs/711-RIA-145/images/2025.AnnualOutageAnalysis.pdf)) `[F]`. Independent vendor surveys report that a large majority of teams have experienced failures their monitoring missed and that suppressed or ignored alerts have caused incidents ([NeuBird 2026 report, as summarized by Logz.io](https://logz.io/glossary/alert-fatigue/), [InfraZen](https://infrazen.io/blog/alert-fatigue-trap-2026)) `[V]`.
2. **The technical core is hard, and published evidence says so.** On OpenRCA 2.0, the best listed configuration reaches 46.4% exact root-cause accuracy and 61.4% F1 on 500 cases with step-wise causal annotations ([Microsoft OpenRCA leaderboard](https://microsoft.github.io/OpenRCA/)) `[F]`. A controlled 2026 study on RCAEval finds that graph structure gives no statistically reliable gain over a plain MLP for root-cause localization, and that a telemetry-blind "culprit prior" reaches 99.7% top-5 in-distribution ([arXiv 2609.27069](https://arxiv.org/html/2609.27069)) `[F]`. Any AEGIS claim of accurate automated diagnosis must therefore be benchmarked against simple baselines, not asserted.
3. **The commercial space is already crowded and moving fast.** Datadog Bits AI now investigates incidents as an AI responder, executes approved fixes, and verifies recovery ([Datadog](https://www.datadoghq.com/products/ai/)) `[V]`; PagerDuty's Paige runs parallel root-cause hypotheses with human approval gating ([PagerDuty](https://www.pagerduty.com/blog/announcements/reliability-in-the-ai-era-ai-that-works-the-incident-with-you/)) `[V]`; Dynatrace performs topology-based fault-tree root-cause analysis ([Dynatrace docs](https://docs.dynatrace.com/docs/dynatrace-intelligence/root-cause-analysis/concepts)) `[F]`. AEGIS cannot claim novelty at the capability level. Its defensible value is as a **reproducible, open, evidence-first reference implementation** with published evaluation — which is exactly what a portfolio project needs, and exactly what vendors do not publish.

### 1.2 Executive recommendation

Build AEGIS as a **narrow, deep, vertically complete incident-intelligence system** rather than as the 20-area platform described in the master directive. Concretely:

- One instrumented microservice environment (OpenTelemetry Demo "Astronomy Shop" or AIOpsLab's applications), fault injection via Chaos Mesh.
- One storage plane (PostgreSQL + pgvector + Parquet), one backend (FastAPI), one orchestration framework (LangGraph).
- A layered diagnostic stack with honest baselines: threshold/robust-z, Isolation Forest, a small temporal model, a topology-aware ranker, and an LLM investigation agent — all evaluated on identical incident-level splits.
- Remediation limited to a small registry of pre-approved, parameterised actions executed against a sandboxed replica, gated by out-of-band authorisation and followed by independent health verification.

This is feasible for one developer with an agentic coding assistant in roughly 16–24 part-time weeks for a defensible MVP, versus 9–15 months for the full directive (Volume 5). The full directive, as written, is not feasible at acceptable quality by one person in a BTech timeframe, and the honest move is to say so.

### 1.3 Where the original brief is technically weakest

| Brief claim / component | Assessment | Recommendation |
|---|---|---|
| "Predict potential failures wherever scientifically feasible" | Failure prediction is feasible only for resource-exhaustion classes with lead time; not for arbitrary logic faults `[I]` | Reframe as "forecast resource saturation with calibrated intervals"; forbid generic "failure prediction" claims |
| Full multi-agent role decomposition (7+ agents) | Published agent benchmarks show compounding error on long-horizon tasks; strongest models ~44.5% success on realistic long-horizon web tasks ([Odysseys, ICML 2026](https://icml.cc/virtual/2026/67951)) `[F]` | Use **one** investigation agent plus deterministic services and 2–3 specialised tool nodes |
| GNN root-cause ranking in production | No reliable advantage demonstrated on RCAEval ([arXiv 2609.27069](https://arxiv.org/html/2609.27069)) `[F]` | Keep GNN as an experimental chapter only |
| Graph database | Not required at student scale `[I]` | PostgreSQL recursive CTEs + NetworkX |
| Kafka/Spark | Unjustified at single-node scale; adds operational failure modes `[I]` | Parquet + DuckDB/Postgres; document the upgrade path |
| Fine-tuning an LLM | No evidence of benefit over RAG for this task class `[I]` | Optional LoRA experiment on log classification only, clearly scoped |
| "Patentable"/"unprecedented" | No prior-art analysis performed; vendor field is mature `[F]` | Remove; claim engineering integration and reproducible evaluation instead |

---

## 2. Validated problem statement

### 2.1 The operational problem, decomposed

Incident response has four separable costs, and they fail for different reasons:

| Stage | Failure mode | Evidence | What actually helps |
|---|---|---|---|
| Detect | Thresholds miss novel baselines; alert storms from one fault | Davis-style aggregation exists specifically because "single-alert spam" accompanies large incidents ([Dynatrace](https://www.dynatrace.com/news/blog/davis-ai-your-personal-interactive-troubleshooting-assistant/)) `[V]` | Multivariate detection with per-service baselines and deduplication by topology |
| Triage | Responders reconstruct context across tools | Datadog's Incident AI is framed around "automating information gathering and surfacing relevant context" ([Datadog docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/incident_ai/)) `[V]` | Context assembly as a first-class, testable component |
| Diagnose | Correlation mistaken for causation; many candidate causes | Dynatrace explicitly states time correlation alone is insufficient and uses topology-constrained fault-tree analysis ([Dynatrace docs](https://docs.dynatrace.com/docs/dynatrace-intelligence/root-cause-analysis/concepts)) `[F]` | Topology-constrained ranking + explicit uncertainty |
| Remediate | Unsafe automation; unclear authority | PagerDuty gates Paige's fixes behind human approval and "permission earned over time" ([PagerDuty](https://www.pagerduty.com/blog/announcements/reliability-in-the-ai-era-ai-that-works-the-incident-with-you/)) `[V]` | Out-of-band authorisation, action registry, verification, rollback |

`[I]` The economically meaningful wedge for a student project is **stage 2+3**: context assembly and evidence-ranked diagnosis. Detection is the most commoditised; remediation is the most dangerous and the hardest to demonstrate credibly.

### 2.2 Cost and scale evidence — with a caution

The market-sizing literature is unusually inconsistent: 2025 AIOps market estimates from different firms range from USD 8.59B ([The Insight Partners](https://www.theinsightpartners.com/reports/aiops-platform-market)) to USD 19.8B ([Future Market Insights](https://www.futuremarketinsights.com/reports/aiops-platform-market)) for the same year `[V]`. This spread is larger than most forecast CAGRs and is a warning: **do not put market-size numbers in the AEGIS README** as if they were established. Use operational statistics from institutional sources instead.

Defensible operational statistics:

- 53% of surveyed operators had an impactful outage in the previous three years (2024 survey, n=768) `[F]` ([Uptime Institute](https://datacenter.uptimeinstitute.com/rs/711-RIA-145/images/2025.AnnualOutageAnalysis.pdf)).
- Cooling failures account for roughly one in eight impactful outages; power remains the leading cause of data-centre outages; IT/network issues were 23% of impactful outages in 2024 `[F]` (same).
- Cyberattacks, especially ransomware, were the leading publicly reported cause of IT service outages in 2024, and publicly reported cyberattacks in 2025 occurred at double the 2020–2024 average rate `[F]` (same).
- ITIC's 2025 survey polled 2,000 organisations and reports hourly downtime cost figures; the specific per-hour distribution should be read from the source PDF rather than quoted second-hand ([ITIC 2025 summary PDF](https://www.lenovo.com/content/dam/lenovo/dcg/global/en/products/servers/itic-2025-global-server-hardware-server-os-reliability-report.pdf)) `[U]`.

`[I]` Implication for AEGIS: the honest problem framing is not "downtime costs billions". It is "diagnosis is slow, context is fragmented, and existing automation is neither auditable nor trustworthy". That framing matches what the vendors themselves emphasise and what a benchmark can measure.

### 2.3 Target users and workflows

| User | Job to be done | AEGIS workflow |
|---|---|---|
| On-call SRE / platform engineer | "What broke, what is the evidence, what do I do next?" | Alert → incident workspace → ranked hypotheses with evidence → runbook excerpt → approval → verification |
| SRE manager | "Are we getting better?" | MTTR/MTTD trends, abstention rate, false-page rate, cost per incident |
| ML/LLM platform owner | "Is the AI reliable?" | Evaluation dashboards, drift monitors, agent trace inspection, model registry |
| Security/compliance reviewer | "What can the AI do, and can we prove it?" | Policy matrix, audit log, approval records, sandbox isolation evidence |
| Forward-deployed engineer (as a role) | "Can this be adapted to a customer's stack?" | Connector abstraction, configurable SLOs/actions, acceptance-test harness |

`[I]` The FDE-flavoured user is strategically important for the career objective: it justifies building **configuration-driven adaptation** and **acceptance tests** rather than hardcoding one demo.

### 2.4 Business-value hypotheses (to be tested, not asserted)

| Hypothesis | Measurement | Why it is testable in a student project |
|---|---|---|
| Evidence-ranked hypotheses reduce time-to-diagnosis | Median simulated diagnosis time, human-in-the-loop study with n≥10 | Use scripted incidents and timed tasks |
| Abstention is better than confident error | Accuracy on abstained vs answered subsets; calibration error | Requires only labelled benchmark incidents |
| Verified remediation reduces unsafe actions to zero | Count of policy violations in adversarial tests | Requires the policy engine plus red-team suite |
| Cost per incident is controllable | Tokens × price + retrieval cost per incident | Direct instrumentation |

---

## 3. Industry analysis: how the market actually solves this today

### 3.1 The four architectural schools

`[I]` Synthesising the vendor documentation reviewed, four distinct approaches exist. Naming them is useful because AEGIS must pick one and defend it.

| School | Mechanism | Exemplars | Strength | Weakness |
|---|---|---|---|---|
| **Topology-causal** | Entity model + dependency graph + fault-tree/probabilistic propagation | Dynatrace Davis ([docs](https://docs.dynatrace.com/docs/dynatrace-intelligence/root-cause-analysis/concepts)) | Deterministic, explainable, low false grouping | Requires deep instrumentation/OneAgent; weak on unseen topologies |
| **Telemetry-LLM** | LLM with tool access over logs/metrics/traces, hypothesis loops | Datadog Bits/Scout ([product](https://www.datadoghq.com/products/ai/)), OpenRCA-style agents | Handles heterogeneous, unstructured evidence; natural explanations | Cost, latency, non-determinism, hallucination risk |
| **Workflow-embedded agents** | Agent sits inside the incident lifecycle (paging, chat, postmortem) | PagerDuty Paige ([blog](https://www.pagerduty.com/blog/announcements/reliability-in-the-ai-era-ai-that-works-the-incident-with-you/)) | Adoption through existing workflow; captures human decisions | Value depends on platform lock-in |
| **Event-analytics/ITSI** | Correlation rules + ML over event streams, service trees | Splunk ITSI ([product](https://www.splunk.com/en_us/products/it-service-intelligence.html)), IBM Concert Operate (formerly Cloud Pak for AIOps) ([IBM support note](https://supportcontent.ibm.com/support/pages/node/6831871)) | Mature, enterprise-grade governance | Heavy deployment, rule maintenance, weaker generative explanation |

AEGIS should be **hybrid topology + telemetry-LLM with evidence control** — the third row of the differentiation table in §5.

### 3.2 Adoption barriers documented in the sources

- **Instrumentation dependency.** Davis's accuracy rests on Smartscape/OneAgent topology and cloud integration `[F]`; a system without a reliable dependency graph cannot reproduce that method.
- **Cost of AI features.** Datadog meters Bits capabilities with AI credits ([Datadog Bits AI docs](https://docs.datadoghq.com/bits_ai/)) `[V]`; PagerDuty ties extra AI actions to plan tier and a signing deadline `[V]`.
- **Trust and authority.** PagerDuty's own framing — autonomy as "permission earned over time" — concedes that customers do not grant unsupervised remediation `[V]`.
- **Evaluation opacity.** None of the vendor pages reviewed publishes incident-level benchmark results with reproducible splits. Microsoft's AIOpsLab and OpenRCA exist precisely because that gap is real `[F]`.

`[I]` This is the single most important strategic finding for the portfolio: **the open, reproducible evaluation harness is the differentiator, not the agent**.

---

## 4. Competitor and open-source landscape

### 4.1 Commercial platforms

| System | Problem addressed | Architecture (public) | Telemetry | AI/ML | Agentic | RCA method | Remediation | Evaluation published | Licensing/cost | Gaps AEGIS can exploit |
|---|---|---|---|---|---|---|---|---|---|---|
| **Datadog Bits AI / Incident AI** | Investigation acceleration inside incident workflow | SaaS; Bits joins incident as responder; "Scout" trained on incident simulations | Native APM/logs/metrics/RUM | ML anomaly detection + LLM | Yes, with approved fixes and recovery verification ([product](https://www.datadoghq.com/products/ai/)) | Evidence-based hypothesis loop | Approved fixes executed | Not public | Commercial, AI credits | No reproducible public benchmark; no local/offline mode |
| **PagerDuty Paige** | On-call toil across lifecycle | PD Reliability Platform; MCP access from preferred AI tool | Events from connected monitoring | LLM agents | Yes; parallel hypotheses ranked by confidence; human approval | Hypothesis ranking + shared memory of past fixes | Runs approved fix; permission earned over time | Not public | Commercial tiered | Depends on PD as system of record; little transparency |
| **Dynatrace Davis** | Alert noise + causal diagnosis | Smartscape topology + causal AI + Grail data store | OneAgent, cloud integrations, OpenTelemetry | Predictive + causal + generative ("hypermodal") ([blog](https://www.dynatrace.com/news/blog/hypermodal-ai-dynatrace-expands-davis-ai-with-davis-copilot/)) | Davis CoPilot agentic workflows ([blog](https://www.dynatrace.com/news/blog/write-the-future-create-your-own-agentic-workflows/)) | Fault-tree analysis over dependency graph; explicitly rejects time-correlation-only | Automation engine (separate product) | Not public in reproducible form | Commercial | Requires deep agent deployment; heavy |
| **New Relic AI** | AIOps + observability | SaaS unified telemetry | OTel-native | ML + AI assistant | AI-strengthened remediation workflows ([press release](https://newrelic.com/press-release/20260324)) | Correlation + AI assistance | Guided | Not public | Commercial usage-based | Similar transparency gap |
| **Splunk ITSI** | Event correlation, service health | Service trees, KPI/entity rules, glass tables | Splunk platform ingest | ML toolkit + AI Assistant | Splunk AI Assistant agentic with read-only ITSI integration ([Splunkbase](https://splunkbase.splunk.com/app/7245)) | Rule/ML correlation | Via automation | Not public | Commercial, ingest-priced | Rule maintenance burden |
| **IBM Concert Operate (ex Cloud Pak for AIOps)** | Cross-domain IT ops | Event management + topology + AI | Broad connectors | ML + gen AI assistants | Roadmap toward agentic ops ([IBM announcement](https://www.ibm.com/new/announcements/ibm-concert-platform-advances-the-path-to-cross-domain-agentic-it-operations)) | Correlation/topology | Governed config changes | Not public | Commercial | Heavy; rebrand churn |

`[V]` for capability claims; `[F]` for "no public reproducible benchmark" only insofar as none was found on the reviewed pages — absence of evidence, not evidence of absence.

### 4.2 Research systems and benchmarks

| System | What it is | Key facts | License | Relevance to AEGIS |
|---|---|---|---|---|
| **AIOpsLab** (Microsoft Research + UIUC/Berkeley/IISc, MLSys 2025) | Framework to deploy cloud envs, inject faults, generate load, export telemetry, and evaluate agents through an Agent-Cloud Interface | Orchestrator + problem definition ⟨T,C,S⟩; symptomatic vs functional faults; Chaos Mesh + flagd; LLM-as-judge optional ([paper](https://proceedings.mlsys.org/paper_files/paper/2025/file/d1f9e4a9f109b6e8b75ed362736f22ec-Paper-Conference.pdf), [repo](https://github.com/microsoft/AIOpsLab)) | Check repo (not verified here) `[U]` | **Primary online evaluation harness candidate** |
| **OpenRCA** (ICLR 2025) | Benchmark of real enterprise failures for LLM RCA | 335 failures, 3 systems, >68 GB telemetry; data collected in China, UTC+8 ([site](https://microsoft.github.io/OpenRCA/)) | Check repo `[U]` | Offline LLM-RCA evaluation; strong "hard benchmark" narrative |
| **OpenRCA 2.0** | Successor with step-wise causal annotations | 500 instances, cross-system, SLI-threshold filtering ([arXiv 2606.27154](https://arxiv.org/html/2606.27154)) | `[U]` | Process-level (not just outcome) scoring |
| **RCAEval** (WWW'25 companion, FSE'26, ASE'24) | Benchmark with 9 datasets, 735 failure cases, 11 fault types, 15+ baselines | MIT; ~16 GB RAM/50 GB disk; HF Parquet 3.4 GB, Zenodo ~5.2 GB → ~38 GB expanded ([repo](https://github.com/phamquiluan/RCAEval)) | MIT (with third-party baseline licences) | **Primary offline benchmark**; runs on an M3 laptop if disk allows |
| **OpenTelemetry Demo (Astronomy Shop)** | Polyglot microservice demo with feature flags | ~16 services across .NET, Go, Java, JS/TS, Kotlin, PHP, Python, Ruby, Rust, C++, Elixir; Docker/K8s; docs CC BY 4.0 ([docs](https://opentelemetry.io/docs/demo/)) | Apache-2.0 (code) `[U to confirm]` | Local fault-injection target |
| **TrainTicket / TrainTicketTrace** | Benchmark microservice system + multi-fault trace dataset | Trace/metric/log dataset collected with Chaos Mesh ([Zenodo](https://zenodo.org/records/17706236)) | `[U]` | Additional dataset for cross-system generalisation |

### 4.3 Comparative feature matrix (AEGIS target vs field)

Legend: ● full · ◐ partial · ○ absent · ? not publicly documented.

| Capability | Datadog | PagerDuty | Dynatrace | AIOpsLab | RCAEval | **AEGIS target** |
|---|---|---|---|---|---|---|
| Multi-source telemetry ingest | ● | ○ (consumes) | ● | ● | ● (offline) | ● (OTLP) |
| Anomaly detection | ● | ◐ | ● | ○ (task only) | ○ | ● + baselines |
| Topology-aware RCA | ◐ | ? | ● | ◐ | ◐ | ● |
| LLM investigation agent | ● | ● | ● | ● (agent under test) | ○ | ● |
| Evidence citation per claim | ◐ | ◐ | ◐ | ○ | ○ | ● (enforced) |
| Uncertainty / abstention | ? | ◐ | ? | ○ | ○ | ● (calibrated) |
| Human-approved remediation | ● (approved fixes) | ● | ◐ | ○ | ○ | ● (out-of-band auth) |
| Independent verification + rollback | ● (verifies recovery) | ◐ | ○ | ○ | ○ | ● |
| Reproducible public evaluation | ○ | ○ | ○ | ● | ● | ● |
| Runs fully local / offline | ○ | ○ | ○ | ◐ | ● | ● |
| Open source | ○ | ○ | ○ | ● | ● | ● |

`[I]` AEGIS cannot win on capability breadth. It can win on **reproducibility + evidence discipline + cost transparency**, all of which are legible in a GitHub repo and in an interview.

### 4.4 Prior-art and novelty position

No patent or prior-art search was performed for this volume. The master directive's language about being "unprecedented" or potentially patentable is **unsupported and should be removed**. What is genuinely uncommon in the public domain:

1. Citation-validity enforcement as a hard gate on the final diagnosis (claim-level support checking, not just RAG faithfulness scoring).
2. Cross-system transfer reporting for RCA — training on one microservice system and testing on another, with the degradation curve published.
3. Cost-per-correct-diagnosis as a first-class metric alongside accuracy.
4. An explicit abstention policy tied to evidence sufficiency thresholds, with the abstention rate reported.

`[I]` Items 2–4 are cheap to implement, hard to fake, and directly address weaknesses documented in the literature (see Volume 2, §2.6).

---

## 5. Credible differentiation

| Differentiator | Why it is credible | Evidence it must produce | Risk it fails |
|---|---|---|---|
| **Evidence-constrained diagnosis** | Vendor claims of "evidence-based" investigation are not measurable from outside ([Datadog blog](https://www.datadoghq.com/blog/datadog-incident-response-ai-features/)) | % of diagnostic claims with valid citations; unsupported-claim rate on held-out incidents | Citation validator becomes a brittle LLM-judge; needs human spot-check |
| **Honest baselines** | Literature shows simple heuristics are strong: max-deviation 0.797 Avg@5 across systems ([arXiv 2609.27069](https://arxiv.org/html/2609.27069)) | Table where AEGIS beats max-deviation and culprit-prior baselines, or an explicit statement that it does not | Baselines win; project must report the negative result |
| **Verification and rollback** | PagerDuty verifies recovery implicitly via SLOs; explicit before/after health checks are rare in open source `[I]` | Evidence artifact per remediation: pre/post metric windows, pass/fail, rollback executed | Sandbox verification may not transfer to production claims |
| **Reproducible incident intelligence** | Benchmarks exist (AIOpsLab, RCAEval, OpenRCA) but few projects publish full eval harnesses | `make reproduce` producing the paper's tables | Compute/time cost of repeated runs |
| **Cost-aware model routing** | vLLM/Ollama cost/latency trade-offs are real and measurable ([Red Hat benchmark](https://developers.redhat.com/articles/2025/08/08/ollama-vs-vllm-deep-dive-performance-benchmarking)) | Cost/latency/quality Pareto curve across local and hosted models | Provider pricing churn invalidates numbers |

**Verdict on differentiation:** credible at the *engineering and evaluation* layer; not credible at the *invention* layer. State it that way in the README.

---

## 6. Implications carried into later volumes

1. Evaluation harness is the spine of the project; choose RCAEval (offline, MIT, laptop-feasible) + AIOpsLab or OTel Demo (online, injected faults).
2. Simple baselines are mandatory and may win; plan the narrative for a negative result.
3. Remediation must be registry-based, sandbox-executed, out-of-band authorised, and independently verified.
4. Do not publish market-size or ROI claims; publish operational metrics from your own runs.
5. Remove novelty/patent language entirely.

---

## 7. Open gaps in this volume

| Gap | Why it matters | How to close |
|---|---|---|
| AIOpsLab licence and hardware floor | Determines whether it is usable on an M3 laptop | Read repo LICENSE + prerequisites; run a single problem |
| No pricing captured for Datadog/PagerDuty/Dynatrace AI features | Cost comparison table is incomplete | Read public pricing pages at implementation time |
| No independent evidence on vendor RCA accuracy | Can't benchmark against them | Accept; compare against open methods only |
| OpenRCA data access/licence not verified | Blocks use of a key benchmark | Check repo download terms and size |
| AIOps market size | Contradictory vendor estimates | Do not use; rely on Uptime Institute operational data |
