# Volume 7 — Gaps, Feasibility and Viability

*Third research pass. Purpose: find every gap that remains after Volumes 1–6, test whether the project can actually be built on the stated hardware and timeline, and test whether it is worth building at all.*

Evidence markers: `[F]` documented fact · `[V]` vendor claim · `[I]` inference or engineering judgement · `[U]` unverified.

---

## 1. Method

A gap is a question whose answer changes a decision. Anything that would not change the build, the evaluation, the licence position or the claim made in a README is not a gap; it is trivia. Each gap below is therefore recorded with three things: what would close it, what it costs to close, and what decision it currently blocks.

The pass used the same source discipline as Volume 6. Repository licences were read from the LICENSE files themselves, hardware floors from the projects' own deployment documentation, prices from the providers' pricing pages, and survey figures from the published report rather than from press coverage of it. Where a number could only be obtained from a content-marketing comparison page, it is marked `[V]` and never used as the sole basis for a decision.

---

## 2. Gap register

Twenty-four gaps were tracked. Nine are now closed, eleven remain open, and four are permanent — they cannot be closed by more research, only managed.

### 2.1 Closed in this pass

| # | Gap | Answer found | Effect |
|---|---|---|---|
| G1 | OpenTelemetry Demo code licence | Apache License 2.0, confirmed from the repository's LICENSE file ([OTel Demo](https://github.com/open-telemetry/opentelemetry-demo)) | Safe to use and to fork; attribution only |
| G2 | OTel Demo hardware floor | Docker Compose v2, 6 GB RAM and 14 GB disk for the full stack, about 3 GB in minimal mode which drops Kafka, accounting and fraud-detection ([OTel Demo docs](https://opentelemetry.io/docs/demo/docker_deployment/)) | Fits a 16 GB machine in minimal mode; full mode does not fit alongside a local LLM |
| G3 | OpenRCA licence | MIT, Microsoft copyright, confirmed from the LICENSE file ([OpenRCA](https://github.com/microsoft/OpenRCA)) | Licence is not the blocker; hardware is |
| G4 | Datadog AI credit pricing | $500 per 500 credits per month on annual commit, $600 month-to-month, $1.30 per credit on demand ([Datadog pricing](https://www.datadoghq.com/pricing/)) | Effective $1.00–$1.30 per credit; the earlier "credit rates unknown" gap is closed |
| G5 | Anthropic price table | Published per-million-token prices, for example Claude Sonnet 5.5 at $2/$10 and Claude Haiku 5.5 at $0.10/$0.50 ([Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)) | Cost model can be run on two providers, not one |
| G6 | ITBench existence and scale | 94 scenarios across SRE, CISO and FinOps; best agents resolved 13.8% of SRE, 25.2% of CISO and 0% of FinOps scenarios ([ITBench paper](https://arxiv.org/abs/2502.05352)) | A second independent benchmark corroborates the low-absolute-accuracy finding |
| G7 | ITBench licence and runtime | Apache-2.0; Kubernetes-based environments provisioned through mise and the ITBench CLI ([ITBench repo](https://github.com/itbench-hub/ITBench)) | Licence is fine; Kubernetes requirement is a hardware constraint |
| G8 | SMD dataset licence | MIT at source, mirrored as CC BY 4.0 on Hugging Face ([SMD mirror](https://huggingface.co/datasets/THULab/SMD)) | Usable for anomaly detection work with attribution |
| G9 | Whether anyone ships this in open source | Yes: HolmesGPT is a CNCF Sandbox SRE agent with 30+ data-source integrations, originally from Robusta with major Microsoft contributions ([HolmesGPT](https://github.com/HolmesGPT/holmesgpt)); kagent is a CNCF Sandbox agent runtime under Apache-2.0 ([kagent](https://www.cncf.io/projects/kagent/)) | The novelty claim is dead; the evaluation claim survives |

### 2.2 Open gaps

| # | Gap | Why it matters | Cost to close |
|---|---|---|---|
| G10 | RCAEval ground-truth integrity: the documented non-uniform column schema that silently zeroes telemetry for most RE1 cases (Volume 6 §2.1) | Any number computed before the audit is untrustworthy | Half a day of null-rate profiling |
| G11 | Whether local models can be trusted for tool selection | Determines whether an offline mode exists at all | One day: 50 scripted tool-choice cases across 3 local models |
| G12 | Real memory footprint of the AEGIS Compose stack | Decides which profile ships as default | Two hours with `docker stats` |
| G13 | Docker Desktop memory available on the actual machine | macOS caps the VM independently of physical RAM | Five minutes in settings |
| G14 | Whether the 17-week estimate is realistic | Drives whether the MVP scope must shrink again | Two-week calibration spike with a measured burn-down |
| G15 | Absence of practitioner input | The product decisions rest on reading, not on interviews | Five 30-minute SRE interviews |
| G16 | No independent evaluation of AEGIS itself | The central claim is currently a plan | Requires the build |
| G17 | Willingness-to-pay evidence | Only matters if the project is pitched commercially | Not worth closing |
| G18 | Security posture untested by an adversary | OWASP mapping exists, no pen test | Optional; a threat-model review is enough at this stage |
| G19 | Judge reliability for the LLM-graded metrics | Could invalidate the qualitative half of the evaluation | Two days of calibration against hand labels |
| G20 | Codex and AI-agent reliability during the build | Affects the timeline, not the design | Emerges during Phase 2 |

### 2.3 Permanent gaps

| # | Gap | Why it cannot close | How it is managed |
|---|---|---|---|
| P1 | No access to genuine enterprise incidents | A student cannot obtain production incident data under NDA | Every fault is labelled synthetic or injected at the point of presentation; no case study language |
| P2 | Novelty | The space is crowded by vendors and by CNCF projects | Drop novelty; claim reproducibility and evidence discipline |
| P3 | Generalisation beyond the benchmark | Benchmarks are narrow; real estates differ | State the claim as "on RCAEval and on injected faults in the demo", never "in production" |
| P4 | Cost of the full 32-deliverable scope | Time is finite and unpaid | Publish the MVP and list the rest as a roadmap |

---

## 3. Feasibility

### 3.1 Hardware

The machine is an M3 MacBook. Apple's specification pages list M3 MacBook Pro and MacBook Air configurations at 8 GB or 16 GB of unified memory, configurable to 24 GB ([Apple specs](https://support.apple.com/en-in/117735)). CPU and GPU share that pool, so container memory, the LLM and the OS all come out of the same budget. Docker Desktop runs containers inside a Linux VM whose memory ceiling is set separately, so the ceiling, not the physical RAM, is what limits the stack.

A 16 GB budget cannot hold the full OTel Demo, a local 8B model and the AEGIS services at once. The measured floors are 6 GB for the full demo and 3 GB for minimal mode ([OTel Demo docs](https://opentelemetry.io/docs/demo/docker_deployment/)); a 7–8B model at 4-bit needs roughly 5 GB ([Ollama sizing guidance](https://taskglass.app/guides/run-ollama-16gb-mac)); PostgreSQL, Redis and the API add about 1 GB. Three profiles follow from that arithmetic, and all three must be tested rather than assumed:

- **Profile A, laptop, hosted LLM.** OTel Demo minimal (3 GB), AEGIS services (1 GB), no local model. Target under 8 GB resident. This is the default for daily development.
- **Profile B, laptop, offline.** OTel Demo minimal, one 7–8B model at 4-bit, AEGIS services. Target 12 GB. Expect contention; measure it.
- **Profile C, evaluation.** OTel Demo full or minimal plus the RCAEval replay harness, no local model, run overnight. Fault injection through Chaos Mesh adds little memory but a lot of CPU.

If the machine turns out to be 8 GB, Profile B is removed and the offline mode becomes a documented, untested option `[I]`.

Storage is the second constraint. OTel Demo needs 14 GB of disk, and RCAEval's 735 cases plus images add several more. The 80 GB OpenRCA requirement was the reason that benchmark was excluded in Volume 6, and nothing here changes it.

### 3.2 Time

The 17-week estimate in Volume 5 was derived by decomposing the MVP into phases and assigning hours to each. It has no empirical basis yet, which is itself a gap (G14). The honest way to test it is a two-week spike that builds only the ingestion path and the detection baseline, then compares actual hours against estimate.

Three failure modes dominate the estimate. Scope drift into the rejected components is the largest: GraphRAG, Kafka and multi-agent debate each look like a weekend and are not. Debugging the observability stack is the second: OTel Collector configuration and metric cardinality routinely consume more time than the application code. Benchmark plumbing is the third: downloading, validating and reshaping RCAEval is data engineering, and Volume 6 already found a schema defect that would have silently produced wrong results.

A student working part-time has roughly 10–15 usable hours a week during term and 25–30 during breaks `[I]`. At 12 hours a week, 17 weeks is about 200 hours. That is enough for a working vertical slice and not enough for the full directive, which is why the scope freeze matters more than the schedule.

### 3.3 Skills

The project assumes competence in Python, FastAPI, SQL, Docker and basic ML. It newly requires four things that are not taught in a typical BTech curriculum: OpenTelemetry collector configuration, chaos engineering with a controlled blast radius, evaluation design with proper splits and confidence intervals, and prompt-level reliability engineering. Of these, the evaluation design is the one that most distinguishes a credible project from a demo, and it is also the one most often skipped `[I]`.

Kubernetes is the largest skill risk. ITBench requires it ([ITBench repo](https://github.com/itbench-hub/ITBench)), AIOpsLab uses Helm and kind ([AIOpsLab](https://github.com/microsoft/AIOpsLab)), and the OTel Demo offers a Kubernetes path. None of that is needed for the MVP, and adding it would trade project depth for infrastructure breadth. The recommendation stands: Docker Compose only, and treat Kubernetes as a documented future extension.

### 3.4 Data

Five sources are viable and three are not.

| Source | Access | Size | Licence | Verdict |
|---|---|---|---|---|
| RCAEval | Public download | 735 cases | MIT ([RCAEval](https://github.com/phamquiluan/RCAEval)) | Primary offline benchmark |
| OTel Demo + own injection | Built locally | Unlimited, self-labelled | Apache-2.0 | Primary online loop |
| SMD | Hugging Face mirror | 38-channel telemetry, 28 machines | MIT / CC BY 4.0 | Anomaly detection only |
| Loghub | Public download | Varies by system | Research-use terms ([Loghub](https://github.com/logpai/loghub)) | Log parsing; cannot be redistributed |
| PSM | Public mirrors | 26 channels | As published | Optional |
| OpenRCA | Google Drive | 68.5 GB | MIT but 32 GB RAM and 80 GB disk | Excluded |
| ITBench | Kubernetes | 94 scenarios | Apache-2.0 | Excluded on hardware |
| AIOpsLab | kind cluster | 100 problems | MIT | Excluded on hardware; used as a comparison reference only |

The pattern is clear: the laptop-feasible datasets are small, and the rigorous benchmarks need infrastructure the machine does not have. That is not a reason to skip evaluation; it is a reason to be precise about what the evaluation covers.

### 3.5 Cost

Volume 6 established $0.006 to $0.44 per incident depending on routing, and about $140 for a 735-case, three-arm sweep at flagship prices ([OpenAI pricing](https://platform.openai.com/docs/pricing.md)). The Anthropic table is in the same range ([Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)), with Haiku 5.5 at $0.10/$0.50 making the cheap arm viable on either provider.

Infrastructure is close to free. Neon's free tier provides 1 GB per project and 100 compute-hours per project per month ([Neon FAQ](https://neon.com/faqs/free-plan-limits-and-quotas)); Fly.io offers a small allowance and a $5 plan ([Fly free plan](https://docs.fly.io/about/free-plan)). A public demo that sleeps when idle costs nothing; one that stays warm costs roughly $5 a month.

Total cash cost to complete the MVP, excluding the machine: under $200, dominated by LLM calls during evaluation `[I]`.

### 3.6 Statistical power

This is the feasibility question nobody asks and everybody should. RCAEval has 735 cases. With a two-proportion comparison at 80% power and α = 0.05, the smallest detectable difference between two arms is about 7 percentage points when the baseline is near 35%, and the 95% confidence interval on a single arm's accuracy is roughly ±3.5 points `[I]`, computed from the normal approximation. At 1,430 cases the detectable difference falls to about 5 points.

Two consequences follow. First, a claim that one method beats another by 3 points on 735 cases is not supportable, and any table that presents such a difference without intervals is misleading. Second, per-dataset analysis is much weaker: splitting 735 cases into RE1, RE2 and RE3 leaves roughly 245 each, where the detectable difference is about 12 points. Subgroup claims should be descriptive only.

This single calculation does more to protect the project's credibility than any amount of additional literature review.

---

## 4. Viability

### 4.1 Is there demand

The most recent large practitioner survey reports that 18% of organisations have already implemented agentic AI and 38% plan to within twelve months, with 30% undecided and 14% with no plans; 72% report being at least somewhat comfortable with AI-generated suggestions during incident response ([SRE Report 2026](https://resources.catchpoint.com/hubfs/Website%20Assets%20-%20Briefs,%20EBooks,%20etc/The%20SRE%20Report%202026%20Catchpoint.pdf)). Those are survey self-reports, not audited adoption, and the sample frame is Catchpoint's audience, so they over-represent large, observability-mature organisations. Read as directional, they support one conclusion: this is a live category, not a speculative one.

The capability gap is equally well documented. Best agents resolve 13.8% of SRE scenarios in ITBench ([ITBench paper](https://arxiv.org/abs/2502.05352)), 11.34% of OpenRCA cases fully ([ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf)), and average 0.21 top-1 on a 2026 fault-injection benchmark ([ACM 2026](https://dl.acm.org/doi/10.1145/3797100)). Demand exists and the technology does not yet meet it. That is the honest framing.

### 4.2 Who else is building it

Three tiers, and the project must be positioned against all three.

**Hyperscaler and observability vendors.** Microsoft's SRE Agent reports 5,400 agents handling 1.47 million incidents with 97.9% autonomous resolution ([case study](https://case-studies.ai/use-cases/process-automation/PA-095-cloud-incident-mitigation-agents-microsoft/)); Datadog sells Autonomous Ops on AI Credits at $1.00–$1.30 per credit ([Datadog pricing](https://www.datadoghq.com/pricing/)); PagerDuty and Dynatrace ship comparable investigation features. None of these are beatable on features.

**AI-native startups.** Resolve AI, NeuBird, Traversal, Cleric and incident.io all sell AI SRE, with funding levels ranging from a $9.8M seed to over $150M `[V]` ([Better Stack comparison](https://betterstack.com/community/comparisons/cleric-alternatives/)). These figures come from a competitor's marketing page and should be treated as indicative only. The relevant point is structural: the category is funded and crowded.

**Open source**, which matters most for a portfolio project. HolmesGPT is a CNCF Sandbox project, originally from Robusta with major Microsoft contributions, that runs an agentic loop over more than thirty data sources including Prometheus, Loki, Datadog, Kubernetes and MCP-based remediation ([HolmesGPT](https://github.com/HolmesGPT/holmesgpt)). It publishes its own evaluation history, with 22 test cases and per-model pass rates from 68% to 100% ([HolmesGPT evals](https://holmesgpt.dev/dev/development/evaluations/history/results_20261028_100941/)). kagent provides a Kubernetes-native runtime for agents under Apache-2.0 ([kagent](https://www.cncf.io/projects/kagent/)).

This is the finding that should reframe the project. A free, CNCF-hosted agent already does tool-driven investigation across a broader integration surface than AEGIS will ever have. Any pitch built on "an AI agent that investigates incidents" is competing with a project that has a foundation, a contributor base and a head start.

### 4.3 What is actually defensible

Four things remain, and only four.

**Verification as a first-class step.** HolmesGPT investigates and can remediate through MCP; the published evidence is about diagnosis accuracy. The gap between "proposed a fix" and "proved the fix worked" is where AEGIS can contribute: a deterministic post-remediation verifier that re-queries the same signals, compares against pre-incident baselines, and refuses to call an incident resolved on the agent's own say-so. That is a small, testable, honest contribution.

**Reproducibility of the evaluation.** Most agent demos report anecdotes. A public harness that runs six arms over a fixed benchmark with incident-level splits, confidence intervals and a stated power analysis is rare and useful. The power analysis in §3.6 is itself a differentiator, because most published comparisons cannot support the differences they claim.

**Cost-aware routing with published numbers.** Token cost per resolved incident, per arm, with the routing policy that produced it.

**Honest failure reporting.** A published taxonomy of where the agent fails, anchored in the silent-failure literature ([arXiv 2606.14589](https://arxiv.org/html/2606.14589)), is more credible than another success story.

What is not defensible: novelty of the idea, breadth of integrations, multi-agent sophistication, or any claim of production readiness.

### 4.4 Career viability

For a BTech student targeting AI engineering roles, the project's value is not the artifact but the evidence of judgement it produces. Three things hiring managers can verify in an interview: whether the candidate can define a benchmark and defend its statistics, whether they can explain why they rejected Kafka and GraphRAG, and whether they can describe a failure they found in their own system. A project that produces those three conversations is worth more than one with more features.

The risk is overselling. A README that says "autonomous self-healing platform" invites one question about production deployments, and the honest answer is that there are none. A README that says "an evaluation harness for LLM-assisted incident remediation, tested on 735 public cases and on injected faults, with published negative results" invites a technical conversation instead.

### 4.5 Commercial viability

Low, and it should be stated plainly. Competing with Datadog and with a CNCF project requires distribution, support and integrations that a solo developer does not have. The realistic commercial paths are indirect: the evaluation harness as a consulting artifact, the verification module as an open-source component others adopt, or the expertise as a route into a company building one of these systems. Any plan that assumes customers should be dropped.

---

## 5. Go/no-go gates

The project should proceed only while these hold. Each gate has a date and a measurable condition, and failing one triggers the stated response rather than more research.

| Gate | When | Condition | If failed |
|---|---|---|---|
| 1. Environment | End of week 1 | Compose stack under 8 GB resident; OTel Demo minimal starts in under 10 minutes | Drop local LLM; switch to hosted-only |
| 2. Data integrity | End of week 2 | RCAEval null-rate audit shows usable telemetry for the cases being evaluated | Restrict evaluation to RE2/RE3 and say so |
| 3. Baseline | End of week 4 | A non-LLM baseline reproduces published RCAEval accuracy within 5 points | Stop; the benchmark or the pipeline is wrong |
| 4. Agent uplift | End of week 9 | The LLM arm beats the best non-LLM arm by more than the detectable difference at 80% power | Report a negative result instead of tuning until positive |
| 5. Safety | End of week 11 | Every remediation passes through policy and verification; no path executes without an approval token | Do not ship remediation; ship diagnosis only |
| 6. Honesty | End of week 14 | Every claim in the README maps to a number in the evaluation report | Cut the claim, not the number |

### 5.1 Kill criteria

Stop the project, rather than shrink it, if any of these is true: the baseline cannot be reproduced at all, which suggests a broken pipeline rather than a research contribution; the laptop cannot run the minimal stack after three configuration attempts, which suggests the environment is wrong for the project; or the work has drifted past week 20 without a working end-to-end path, which suggests the scope was misjudged and should be reset rather than patched.

---

## 6. Revised risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Scope drift back to rejected components | High | High | Gates above; a written list of rejected components with reasons |
| Benchmark plumbing consumes the schedule | High | Medium | Two-week data spike before any modelling |
| No measurable uplift from the LLM arm | Medium | Low | Negative result is publishable and honest |
| Hardware contention blocks the online loop | Medium | High | Three profiles; hosted LLM default |
| Overclaiming in the README | Medium | High | Claim-to-number audit as gate 6 |
| Security incident through a tool | Low | High | Read-only tools in MVP; remediation simulated |
| Time lost to Kubernetes or Kafka curiosity | Medium | Medium | Documented as out of scope |
| Judge-based metrics prove unreliable | Medium | Medium | Human-anchored calibration; report agreement |

---

## 7. What would change these conclusions

Falsifiers, stated in advance so the report can be wrong in a useful way. If OpenRCA or ITBench releases a laptop-feasible subset, the hardware exclusion weakens and the benchmark plan should expand. If HolmesGPT publishes a verification-and-remediation evaluation showing deterministic post-checks, the differentiation in §4.3 shrinks to reproducibility alone. If RCAEval's schema defect turns out to affect fewer cases than Volume 6 suggested, the restriction in gate 2 lifts. If a 16 GB machine turns out to run the full demo plus a local model comfortably, Profile B becomes the default. If practitioner interviews show that verification is not a felt pain, the project's centre of gravity should move to detection quality.

---

## 8. Remaining verification handoff

Twelve tasks for an independent agent, each with an expected output. They are ordered so that the cheap, decision-changing ones come first.

1. Read `docker-compose.yaml` and the Makefile of the OTel Demo; record the exact service list and any memory limits per service. Output: a table of services and declared limits.
2. Run the minimal profile and record `docker stats` after ten minutes. Output: peak and steady-state memory.
3. Clone RCAEval, download one dataset split, and profile null rates per column per case. Output: a null-rate table and a list of cases with missing telemetry.
4. Reproduce one published baseline from the RCAEval paper. Output: a number and the command that produced it.
5. Enumerate the Loghub systems and their licences; confirm which are usable without registration. Output: a licence table.
6. Check whether OpenRCA publishes a reduced or sampled variant that fits in 16 GB. Output: yes/no with a link or an explicit "not found".
7. Verify the ITBench scenario count discrepancy between the paper (94) and the repository (6 SRE, 4 CISO categories, 1 FinOps). Output: the authoritative count and its source.
8. Confirm HolmesGPT's licence from its repository and list its evaluation methodology. Output: licence, test count, judge method.
9. Test three local models on 50 scripted tool-selection cases. Output: accuracy per model with intervals.
10. Confirm the current stable versions of LangGraph, FastAPI, PostgreSQL, pgvector and DuckDB. Output: a pinned version list.
11. Read the OWASP agentic list and map each item to a test that can be automated. Output: a table of ten rows.
12. Price the full evaluation sweep on both OpenAI and Anthropic tables at expected token counts. Output: two totals with the arithmetic shown.

Each task is designed so that a wrong answer is detectable. That is the point of a verification handoff: not to confirm what the primary author believes, but to make disagreement cheap.

---

## 9. Sources for this volume

New sources introduced here, all fetched directly: the OTel Demo LICENSE and deployment documentation, the OpenRCA LICENSE, the Datadog pricing page, the Claude pricing page, the ITBench paper and repository, the SMD mirror, the Catchpoint SRE Report 2026, the HolmesGPT repository and evaluation history, the kagent CNCF page, Apple's M3 specification pages, and the Better Stack comparison page marked `[V]`. Full entries with dates are in section N of the source registry.
