# AEGIS Research Foundation — Volume 2
## Academic Literature, Datasets and Licensing, Classical ML, Deep Learning, Root-Cause and Graph Intelligence

**Research date:** 6 December 2026
**Evidence convention:** `[F]` documented fact · `[V]` vendor/marketing claim · `[I]` inference/engineering judgement · `[U]` unverified.
**Note on recency:** several 2026 preprints are cited. Preprints are labelled as such and are not treated as settled results. Where a paper's claims are load-bearing for an AEGIS decision, that is stated explicitly.

---

## 1. How this review is organised

The directive asked for organisation by theme, not bibliography. Five themes:

- **T1** Anomaly detection in metrics and time series
- **T2** Log-based anomaly detection and parsing
- **T3** Trace analysis and microservice fault localisation
- **T4** Root-cause ranking with topology, causality and graphs
- **T5** LLM/agentic diagnosis, evaluation methodology and reliability

For each paper: problem, method, data, metrics, limitations, reproducibility, code, and an AEGIS disposition (implement / adapt / benchmark / reject).

---

## 2. Theme T1 — Metrics and time-series anomaly detection

### 2.1 Foundational and representative work

| Paper | Venue / year | Method | Data | Reported result | Limitations | Code | AEGIS disposition |
|---|---|---|---|---|---|---|---|
| **OmniAnomaly** (Su et al.) | KDD 2019 | Stochastic RNN (GRU + planar NF + VAE) reconstructing multivariate series; POT thresholding | SMD, SMAP, MSL | F1 ~0.85 on SMD per paper `[U exact]` | Heavy per-entity training; threshold sensitivity | [NetManAIOps/OmniAnomaly](https://github.com/NetManAIOps/OmniAnomaly) | **Adapt** as one deep baseline; not production default |
| **USAD** (Audibert et al.) | KDD 2020 | Adversarial autoencoder, unsupervised | SMD, SWaT, etc. | Competitive F1 at low cost | Point-adjustment dependency | Available | Benchmark |
| **TranAD** | VLDB 2022 | Transformer + self-conditioning + focus score | SMD, SWaT, MSL, SMAP | Strong F1 | Memory-hungry attention | Available | Benchmark |
| **Anomaly Transformer** | ICLR 2022 | Association discrepancy | Multiple | Strong unsupervised F1 | Cost; tuning | Available | Reject for production; benchmark only |
| **PatchTST / DLinear** | ICLR 2023 / AAAI 2023 | Patch transformers; linear decomposition | Forecasting benchmarks | DLinear often beats transformers | Forecasting ≠ detection | Available | Adapt DLinear as cheap forecasting baseline |

`[I]` The pattern across this literature is that **no architecture dominates once evaluation is corrected**; complexity buys small, unstable gains. This directly supports a "simple-first" production stack.

### 2.2 The evaluation problem — the most important finding in T1

- Point adjustment (PA) inflates F1 by design: "most studies apply a peculiar evaluation protocol called point adjustment (PA) before scoring… PA has a great possibility of overestimating the detection performance" ([Kim et al., arXiv 2109.05257](https://arxiv.org/html/2109.05257)) `[F]`.
- The ICML 2024 position paper documents flawed metrics, inconsistent benchmarking, and leakage across the field ([Quo Vadis, Unsupervised TSAD?](https://icml.cc/media/icml-2024/Slides/33889.pdf)) `[F]`.
- Dataset audits find SWaT/WADI/MSL/SMAP unsuitable for multivariate evaluation because of distribution and labelling problems ([arXiv 2606.02670](https://arxiv.org/html/2606.02670)) `[F]`.
- Initialisation and window-size effects alone can move results materially ([arXiv 2408.06620](https://arxiv.org/html/2408.06620)) `[F]`.

**Design consequences for AEGIS (mandatory):**

1. Report **both** point-wise and event-wise (range-based) metrics; never report PA-F1 alone.
2. Report detection delay and false-alarm rate per day, not just F1.
3. Fix random seeds and publish the seed sweep; report median and IQR.
4. Split by **incident**, not by window, and never let overlapping windows cross splits.
5. Include a trivial baseline (static threshold, robust z-score) in every results table.

---

## 3. Theme T2 — Log parsing and log anomaly detection

### 3.1 Datasets and parsing

| Resource | Facts | Licence | AEGIS use |
|---|---|---|---|
| **Loghub** | 19 datasets; HDFS_v1 1.47 GiB / 11,175,629 lines / labelled; HDFS_v2 16.06 GiB / 71.1M lines; OpenStack 58.6 MiB / 207,820 lines / labelled; BGL 708.8 MiB / 4,747,963 lines / labelled; Thunderbird 29.6 GiB / 211.2M lines / labelled ([repo](https://github.com/logpai/loghub)) | Free for research/academic; no explicit OSI licence on page `[U]` | Log parsing + anomaly detection experiments |
| **Loghub-2.0** | Re-annotated, structured log parsing benchmark; addresses scale/representativeness limits of Loghub ([ISSTA 2024 paper](https://arxiv.org/html/2308.10828v2)) | Research use `[U]` | Parsing evaluation; template extraction |
| **HDFS block labels** | Labels at block (sequence) level, not line level ([FastLogAD discussion](https://arxiv.org/html/2404.08750)) `[F]` | — | Sequence-level anomaly task design |

`[I]` Loghub's licence ambiguity is a real publication risk. Treat Loghub as "research/academic use, cite the paper, do not redistribute" and record that decision in `DATA_POLICY`.

### 3.2 Methods

| Paper | Venue/year | Method | Metrics reported | Limitations | AEGIS disposition |
|---|---|---|---|---|---|
| **DeepLog** (Du et al.) | CCS 2017 | LSTM over log-key sequences; parameter-value anomaly detection | Precision/recall on HDFS | Needs parsing; assumes stable templates | **Implement** as the canonical deep baseline ([paper](http://dl.acm.org/doi/10.1145/3133956.3134015)) |
| **LogBERT** (Guo et al.) | arXiv 2021 | BERT with masked-log-key + volume-hypersphere objectives | F1 on HDFS/BGL/Thunderbird | Compute cost; template dependence | **Benchmark**, optionally adapt small variant ([paper](https://arxiv.org/html/2103.04475)) |
| **Loglizer toolkit** | — | Classical detectors (PCA, IF, SVM, LR) over log features | Varies | Dated | **Implement** as classical baselines |
| **Drain** | — | Fixed-depth parse tree | Parsing accuracy | Rule-bound | **Implement** for parsing (fast, dependency-free) |

`[I]` Recommended log pipeline: Drain-style parsing → template-ID sequences → (a) classical count/TF-IDF features for fast baselines, (b) small transformer or GRU for the deep baseline. Avoid LLM-based parsing in the hot path (cost + latency + non-determinism).

---

## 4. Theme T3 — Traces and microservice fault localisation

| Work | Venue/year | Idea | Strengths | Weaknesses | Disposition |
|---|---|---|---|---|---|
| **TraceRCA** | ISSRE 2021 | Trace structure + suspicious-set + statistical tests to localise root-cause service | Interpretable, cheap | Assumes traces are complete; service-level granularity | **Adapt** — strong baseline ([RCAEval baseline list](https://github.com/phamquiluan/RCAEval)) |
| **MicroRank** | WWW 2021 | PageRank over service call graph with latency-weighted edges | Simple, explainable | Depends on graph quality | **Implement** as graph baseline |
| **MicroRCA** | — | Correlates anomaly scores with topology | Lightweight | Weak on multi-fault | Benchmark |
| **MicroIRC** | JSS 2024 | Instance-level (pod) localisation from metrics | Finer granularity | Newer, less validated | Benchmark if time permits ([DOI](https://dl.acm.org/doi/10.1016/j.jss.2024.112145)) |
| **Sleuth** | 2023 | Unsupervised GNN over traces | Scales to large systems | Requires trace graph construction | Benchmark only ([DOI](https://dl.acm.org/doi/10.1145/3623278.3624758)) |
| **CHASE** | arXiv 2024 | Causal hypergraph over multimodal telemetry | Multimodal fusion | Complexity, limited independent replication | Benchmark only ([paper](https://arxiv.org/html/2406.19711)) |

`[I]` Trace-based localisation is the most cost-effective diagnostic signal for microservices: traces give explicit call structure, which is closer to causal evidence than metrics correlation.

---

## 5. Theme T4 — Root-cause ranking: topology, causality, graphs

### 5.1 The critical negative result

A 2026 controlled study asks whether graph structure earns its place in microservice RCA ([arXiv 2609.27069](https://arxiv.org/html/2609.27069)) `[F]`:

- RE1 (375 injections, Online Boutique / Sock Shop / Train Ticket): graph encoder 0.867 Avg@5 vs flat MLP 0.864 vs graph encoder without neighbour messages 0.862; paired Wilcoxon p=0.844 and p=0.313 — **no significant gain**.
- Cross-system transfer: MLP 0.671, graph model 0.613, no-neighbour control 0.512 — the graph model **underperforms** the MLP.
- A telemetry-blind culprit prior (frequency of which service was injected) scores 0.488 Avg@5 in-distribution and places the culprit in top-5 for **99.7%** of held-out incidents — i.e., a naive prior nearly solves the in-distribution benchmark.
- A max-deviation heuristic scores **0.797 Avg@5 both in-distribution and cross-system**, beating learned models on transfer.
- On RE2 with full telemetry everything is near ceiling (AC@1 ≈ 0.96–0.98), so differences are uninformative.

`[I]` Three consequences that must shape AEGIS:

1. RCAEval-style benchmarks are partly measuring **dataset bias** (which service gets injected), not diagnostic skill. AEGIS must report prior-adjusted metrics and cross-system transfer.
2. Deep graph models are a **research chapter**, not a product component.
3. A "boring" evidence-based ranker (deviation + topology distance + temporal precedence) is a credible, defensible core.

### 5.2 Causal methods

| Method | Idea | Practicality on a laptop | Risk | Disposition |
|---|---|---|---|---|
| **CausalRCA** | Granger-style causal graph + propagation | Moderate; included in RCAEval | Assumes stationarity, linear-ish effects | Benchmark |
| **RCD** | Root-cause discovery via randomised controlled injection | Requires intervention ability | Only works in controlled envs | Adapt for synthetic fault-injection analysis |
| **CIRCA** | Causal inference with latent confounders | Heavy | Complex | Benchmark |
| **BARO** | Multivariate anomaly + change-point attribution | Light | Metric-only | **Implement** as strong baseline |
| **PC/GES (causal discovery)** | Learn DAG from observational data | Possible with `causal-learn` | Unreliable with few samples, latent confounders | Experimental only |

`[I]` Honest framing: AEGIS performs **evidence-weighted attribution**, not causal discovery. Call it that in the docs; it is both more accurate and more defensible in an interview.

### 5.3 Graph storage decision

- PostgreSQL recursive CTEs + `networkx`/`igraph` in-process handle 10²–10⁴ node service graphs comfortably `[I]`.
- Neo4j adds operational cost and a second query language for no measured benefit at this scale `[I]`.
- **Decision:** PostgreSQL as source of truth for topology edges; materialised adjacency in memory; document the migration path if the graph exceeds ~10⁵ edges.

---

## 6. Theme T5 — LLM and agentic diagnosis, plus evaluation methodology

### 6.1 Benchmarks

| Benchmark | Design | Headline numbers | Implication |
|---|---|---|---|
| **OpenRCA** (ICLR 2025) | 335 real failures, 3 systems, >68 GB telemetry; LLM must locate root cause with code-driven data access | Best listed OpenRCA 2.0 accuracy 46.4%, F1 61.4%, any-hit 88.8% ([leaderboard](https://microsoft.github.io/OpenRCA/)) | Frontier LLMs are far from solving RCA; **any-hit ≫ all-hit** means agents find candidates but not exact cause sets |
| **OpenRCA 2.0** | 500 instances with step-wise causal annotations; SLI-threshold filtering ([arXiv 2606.27154](https://arxiv.org/html/2606.27154)) | Process supervision improves credit assignment | Evaluate the *investigation trajectory*, not just the answer |
| **AIOpsLab** (MLSys 2025) | Live cloud, injected faults, agent interface, LLM-as-judge | Task types: detection, localisation, RCA, mitigation ([paper](https://proceedings.mlsys.org/paper_files/paper/2025/file/d1f9e4a9f109b6e8b75ed362736f22ec-Paper-Conference.pdf)) | Online evaluation is possible but operationally heavy |
| **RCAEval** | 735 cases, 9 datasets, 15+ baselines | Provides reproducible offline leaderboard ([repo](https://github.com/phamquiluan/RCAEval)) | Best offline harness for a student |

### 6.2 Agentic RCA methods

| System | Approach | Evidence | Disposition |
|---|---|---|---|
| **Flow-of-Action** (WWW'25 companion) | SOP-constrained multi-agent RCA with tool orchestration | Published at WWW'25 ([DOI](https://dl.acm.org/doi/10.1145/3701716.3715225)) | **Adapt** the SOP-as-control-flow idea into a LangGraph state machine |
| **MicroRCA-Agent** (arXiv 2509.15635) | LLM agent combining metric/log/trace tools | Preprint, 2025 ([paper](https://arxiv.org/html/2509.15635)) | Benchmark idea; verify claims |
| **TAMO** (arXiv 2504.20462) | Tool-assisted LLM agent with multi-modal observations | Preprint ([paper](https://arxiv.org/html/2504.20462)) | Reference architecture |
| **GALA** (arXiv 2508.12472) | Graph-augmented LLM agentic workflow | Preprint; questions whether graph helps ([paper](https://arxiv.org/abs/2508.12472)) | Read alongside the negative result in §5.1 |
| **AgentDebug** (arXiv 2509.25370) | Failure attribution and feedback for agents | +24% all-correct accuracy vs strongest baseline on AgentErrorBench `[F preprint]` ([paper](https://arxiv.org/html/2509.25370)) | Adapt for agent self-correction experiments |

`[I]` Consensus across these systems: the winning ingredient is **tool discipline and structured observation**, not agent count. Multi-agent role-play adds coordination failure modes. This supports a single investigating agent with typed tools.

### 6.3 Agent reliability evidence

- Long-horizon success is poor: strongest models reach 44.5% on 200 realistic long-horizon web tasks ([Odysseys, ICML 2026](https://icml.cc/virtual/2026/67951)) `[F]`.
- Errors compound multiplicatively in agentic pipelines ([arXiv 2608.00794](https://arxiv.org/html/2608.00794v1)) `[F preprint]`.
- Consequence: AEGIS must budget for **partial failure**, checkpoint every step, cap tool calls, and treat "insufficient evidence" as a valid terminal state `[I]`.

### 6.4 Methodological commitments for AEGIS evaluation

`[I]` Derived from the above, these are non-negotiable:

1. Incident-level splits; no overlapping windows across train/test.
2. Prior-adjusted metrics and cross-system holdout for RCA.
3. Trajectory metrics (tool-call validity, steps to diagnosis) alongside answer metrics.
4. Cost and latency reported per incident.
5. Negative results published in the repo.
6. Baselines: static threshold, robust z, Isolation Forest, BARO-style deviation, max-deviation heuristic, MicroRank, and an LLM-only no-tool variant.

---

## 7. Dataset discovery and validation matrix

### 7.1 Core recommended set (minimal, high value)

| Dataset | Source URL | Content | Size | Labels | Licence | Hardware | AEGIS role |
|---|---|---|---|---|---|---|---|
| **RCAEval RE1/RE2/RE3** | [github.com/phamquiluan/RCAEval](https://github.com/phamquiluan/RCAEval) | Metrics (±logs/traces) + root-cause service/indicator for Online Boutique, Sock Shop, Train Ticket | 735 cases; HF Parquet 3.4 GB; Zenodo 5.2 GB → ~38 GB | Yes (service + indicator) | MIT (repo); third-party baselines vary | ≥8 cores, 16 GB RAM, ~50 GB disk | **Primary offline RCA benchmark** |
| **OpenRCA / 2.0** | [microsoft.github.io/OpenRCA](https://microsoft.github.io/OpenRCA/) | Enterprise failures with logs/metrics/traces | 335 cases / >68 GB (2.0: 500 instances) | Yes | `[U]` verify repo | External disk likely required | LLM-agent RCA evaluation; "hard benchmark" narrative |
| **Loghub (HDFS_v1, OpenStack, BGL)** | [github.com/logpai/loghub](https://github.com/logpai/loghub) | Raw logs | 1.47 / 0.06 / 0.71 GiB | Yes (sequence/block or label column) | Research/academic use | Laptop | Log anomaly detection baselines |
| **SMD (Server Machine Dataset)** | via [OmniAnomaly](https://github.com/NetManAIOps/OmniAnomaly) | 28 machines × 38 metrics | ~ few GB | Point labels | Research use `[U]` | Laptop | Multivariate detection experiments |
| **OTel Demo telemetry (self-generated)** | [opentelemetry.io/docs/demo](https://opentelemetry.io/docs/demo/) | Logs, metrics, traces from 16 services | Grows with runtime | No (you inject) | Apache-2.0 `[U]` | Docker Desktop, 8–16 GB | Online fault-injection and agent evaluation |
| **AIOpsLab problems (self-generated)** | [github.com/microsoft/AIOpsLab](https://github.com/microsoft/AIOpsLab) | K8s-deployed apps + injected faults | Environment-dependent | Yes (oracle) | `[U]` | Kubernetes; 16 GB is tight | Online evaluation, comparable to published agent results |

### 7.2 Secondary / optional

| Dataset | Why optional | Caveat |
|---|---|---|
| TrainTicketTrace ([Zenodo](https://zenodo.org/records/17706236)) | Cross-system transfer | 2.5 GB; schema differs from RCAEval |
| NAB | Streaming detection sanity check | Not microservice-specific |
| SWaT/WADI | Water-treatment ICS | Small, distribution issues ([arXiv 2606.02670](https://arxiv.org/html/2606.02670)) |
| Thunderbird (211M lines) | Scale test for parsing | 29.6 GB; not needed for MVP |
| AIOps Challenge datasets | Real operator data | Access/licence varies by year `[U]` |

### 7.3 Unified incident and telemetry schema (proposal)

`[I]` A single canonical schema prevents the classic failure where each experiment has its own ad-hoc format.

```
Incident
  incident_id (uuid)          # stable, used for splits
  system_id                   # e.g. "rcaeval-re1-trainticket"
  start_ts, end_ts (utc)
  detection_ts (nullable)
  severity
  labels: root_cause_services[], root_cause_indicators[], fault_type
  provenance: {source: benchmark|injected|synthetic, licence, collection_notes}

TelemetryRecord (Parquet, partitioned by system/date)
  ts, system_id, entity_type (service|pod|node|db), entity_id
  signal (metric|log|trace|event)
  name, value, unit
  attributes: map<string,string>
  trace_id / span_id (nullable)
  ingest_ts, source_file

Diagnosis
  diagnosis_id, incident_id, model_version
  hypotheses: [{service, indicator, score, evidence_refs[], rationale}]
  confidence, abstained(bool), abstain_reason
  citations: [{claim_id, evidence_ref, supports(bool)}]

Action
  action_id, incident_id, action_type, parameters, policy_decision
  approver, approval_ts, expiry_ts, idempotency_key
  pre_health, post_health, verification_result, rolled_back(bool)
```

**Leakage controls (mandatory):**

| Leakage type | Control |
|---|---|
| Temporal | Split by incident start time; forbid training on any window overlapping a test incident |
| Overlapping-window | Purge/embargo windows around split boundaries |
| Incident-level | Group by `incident_id` in all CV folds |
| Benchmark contamination | Never tune prompts on the test suite; freeze prompts before final run; record prompt hashes |
| Prior/name leakage | Report metrics with and without service-name features; report culprit-prior baseline |
| Label leakage in logs | Strip error text that names the injected fault when evaluating log models `[I]` |

### 7.4 Synthetic vs real data — disclosure policy

`[I]` AEGIS will mostly use **experimentally injected** incidents. The documentation must state, per dataset and per result table:

- provenance (`benchmark` | `injected` | `synthetic`)
- injection tool and fault catalogue
- that no result represents a real enterprise incident
- that transfer to production is unproven

This is both an integrity requirement and a differentiator: most portfolio projects blur this line.

---

## 8. Classical ML: what belongs in production

| Technique | AEGIS role | Accuracy | Latency | Interpretability | Verdict |
|---|---|---|---|---|---|
| Robust z-score / MAD | Per-entity baseline detector | Low–moderate | µs | High | **CORE** (baseline + guard) |
| Static thresholds | Comparison baseline | Low | ns | High | **CORE** (baseline only) |
| Isolation Forest | Multivariate detector | Moderate | ms | Low–moderate | **CORE** |
| One-Class SVM | Alternative detector | Moderate | ms | Low | Experimental |
| PCA reconstruction | Dense metric anomaly | Moderate | ms | Moderate | Experimental |
| Logistic regression | Fault-type classifier | Moderate | µs | High | **CORE** (calibrated) |
| Random Forest / LightGBM | Fault-type + severity | Good | ms | Moderate (SHAP) | **CORE** (LightGBM) |
| XGBoost | Same | Good | ms | Moderate | Alternative; pick one |
| K-means / DBSCAN | Alert/incident clustering, dedup | n/a | ms | Moderate | **CORE** for dedup |
| SHAP | Explanation surface | n/a | ms–s | High | **CORE** (for tabular models) |
| Optuna | Hyperparameter search | n/a | offline | n/a | **CORE** (experiments) |
| Probability calibration (isotonic/Platt) | Abstention thresholds | n/a | µs | High | **CORE** |

`[I]` Minimal production set: robust-z, Isolation Forest, LightGBM (fault class), calibrated logistic (confidence), K-means (dedup), SHAP. Everything else is an experiment. This is defensible and cheap.

---

## 9. Deep learning: architectures and a realistic plan

### 9.1 Architecture assessment

| Architecture | Best use in AEGIS | Cost on M3 | Verdict |
|---|---|---|---|
| MLP | Tabular RCA ranking baseline | Minutes | **CORE baseline** |
| 1D CNN | Local metric patterns | Minutes | Experimental |
| GRU / LSTM | Metric forecasting, log sequences | Minutes–hours | **Deep baseline** (DeepLog-style) |
| TCN | Long receptive field forecasting | Minutes | Optional |
| Autoencoder / VAE | Unsupervised detection | Minutes | Experimental; VAE only if justified |
| Transformer (time series) | PatchTST-style forecasting | Hours | Experimental |
| Small transformer (log BERT) | Log anomaly | Hours (fine-tune small model) | Experimental |
| GNN (GCN/GAT) | Topology-aware ranking | Hours | **Experimental only** — see §5.1 |
| Contrastive/self-supervised | Representation learning | Hours–days | Reject for MVP |

### 9.2 Framework and hardware reality

- PyTorch's MPS backend enables GPU training on Apple Silicon but **does not support `float64`/`complex128`** ([PyTorch MPS docs](https://docs.pytorch.org/docs/stable/notes/mps.html)) `[F]`; unified memory is shared between CPU and GPU ([HF Apple Silicon guide](https://huggingface.co/docs/transformers/apple_silicon)) `[F]`.
- Practical implication: use `float32`, keep batch sizes small, avoid ops that silently fall back to CPU, and benchmark before assuming speedup `[I]`.
- Recommend **PyTorch only**. TensorFlow/Keras adds a second ecosystem with no benefit here; document the choice in `DECISIONS.md` `[I]`.

### 9.3 Recommended input representations

| Signal | Representation | Rationale |
|---|---|---|
| Metrics | Per-entity rolling windows, robust-scaled, with missingness mask | Scale invariance across services |
| Logs | Drain template IDs → sequence; plus TF-IDF of templates | Cheap, stable, interpretable |
| Traces | Per-trace span tree → (service, operation, duration, status, depth) tuples | Preserves call structure |
| Topology | Edge list with call volume + latency | Used by ranker, not necessarily by a GNN |

### 9.4 Minimum meaningful neural experiment (research highlight)

`[I]` Recommended: **"Does sequence modelling beat deviation scoring for microservice fault localisation under distribution shift?"**

- Models: max-deviation heuristic; MLP on window features; GRU on window sequences; same models with topology edge features.
- Evaluation: RCAEval RE1 in-distribution + cross-system holdout; report Avg@1/@3/@5, MRR, prior-adjusted scores.
- Expected outcome (from §5.1): small in-distribution gains, degradation under transfer. Publishing that honestly is a stronger research artifact than a fabricated win.

### 9.5 Loss, optimisation, metrics

| Choice | Recommendation |
|---|---|
| Detection loss | Focal or weighted BCE (class imbalance) |
| Ranking loss | Listwise (softmax cross-entropy over candidate services) + MRR monitoring |
| Forecasting loss | Quantile loss (gives intervals for uncertainty) |
| Optimiser | AdamW, lr 1e-3 → cosine decay |
| Regularisation | Dropout 0.1–0.3, early stopping on validation incidents |
| Metrics | Event-wise P/R/F1, AUPRC, detection delay, Avg@k, MRR, ECE |

---

## 10. Answers to the directive's explicit questions

**"Should AEGIS implement, adapt, benchmark, or reject each method?"**

- Implement: robust-z, Isolation Forest, LightGBM, calibrated LR, K-means dedup, Drain parsing, DeepLog-style GRU, BARO-style deviation attribution, MicroRank PageRank, max-deviation heuristic.
- Adapt: TraceRCA suspicious-set logic, Flow-of-Action SOP control flow, TAMO tool schema.
- Benchmark: LogBERT, OmniAnomaly, TranAD, CausalRCA, CIRCA, RCD, Sleuth, CHASE, GNN ranker.
- Reject (for now): Anomaly Transformer in production, contrastive pretraining, VAE unless a specific hypothesis needs it, any graph database.

**"Is a graph database necessary?"** No. PostgreSQL + in-memory graph is sufficient below ~10⁵ edges `[I]`.

**"Which open research questions are student-scale?"**

1. Does prior-adjustment change the ranking of RCA methods on RCAEval? (Replication + extension of arXiv 2609.27069.)
2. Does citation-constrained generation reduce unsupported diagnostic claims compared with free-form generation?
3. How much does topology knowledge help when telemetry is partially missing? (Masking study.)
4. What is the cost/accuracy Pareto frontier across local (7–9B) and hosted models for RCA?
5. Can calibrated abstention beat forced answers on OpenRCA-style tasks at equal coverage?

---

## 11. Gaps in this volume

| Gap | Impact | Closure |
|---|---|---|
| Exact per-paper F1 numbers not all re-verified from PDFs | Quoted results could be imprecise | Verify before citing in the final README; prefer "reported by authors" phrasing |
| OpenRCA licence/access unverified | May block use | Check repo and download instructions |
| Several 2026 preprints unrefereed | Load-bearing claims (graph negative result) rest on a preprint | Replicate the key comparison locally before relying on it |
| TrainTicketTrace schema unverified | Cross-system transfer design uncertain | Inspect files |
| No hardware benchmark of RCAEval on M3 executed | Disk/RAM feasibility assumed | Run one suite and record time/RAM |
