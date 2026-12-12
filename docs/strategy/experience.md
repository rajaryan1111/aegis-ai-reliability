# Operator experience and hiring review

[Decision brief](README.md) · 12 December 2026

## What was observed

This was a heuristic walkthrough of the actual protected deployment in authenticated Chrome. It was not a user study. The desktop observation was a saved dark-theme cart case at minute 7, rather than a newly onboarded default account. Narrow-screen and error-state judgments also use the existing [browser regression evidence](../WORKLOG.md) and [viewer implementation](../../research/experiments/p5/ui/replay.js). The prior responsive matrix was not repeated. No changes to the user interface were made.

The top bar separates Overview, Services and Evidence, with a read-only marker and theme selector. Synthetic environment and Incident replay are prominent. The timeline shows minute 7 of 12. One of four services is breaching. The chart and table agree on 343 ms for cart, seven failures and 121 cart requests. The summary shows 484 total requests. The first crossing was minute 6. The chart's dashed 200 ms limit is a useful visual anchor. The unfilled time axis after minute 7 can look like missing data.

The ranking gives cart **18.60**. A reproducible explanation is |343 − 64| / 15 = 18.6 for latency. This is a scaled distance. It is neither a percentage nor a probability. The recommendation says to inspect cart, calls the cause unconfirmed and explicitly disables model inference. This is appropriate. The UI does not explain near the number why the next step follows, show what could contradict it or reveal whether data arrived late. The top-line request count is a sum across services. Never label it unique customers or transactions.

## Simulated perspectives

| Perspective | Likely first success | Friction or misinterpretation | Proposed minimal improvement |
|---|---|---|---|
| First visit | Understands a synthetic incident is being replayed | No reason to choose one minute over another | One short task near the timeline, “Find when cart first crossed 200 ms” |
| Junior developer | Spots red flags and a clear rank order | Confuses deviation with confidence, total requests with cart requests | Inline formula disclosure using actual values and denominators |
| Experienced SRE | Checks the threshold and first crossing quickly | Cannot identify affected revision, evidence age, competing causes or service owner | Show source time, unaffected control and next discriminating check |
| DevOps | Steps through onset and sees recovery | A release cannot be joined to the timeline | Revision and rollout band with a link to the source record |
| Platform engineer | Appreciates deterministic scope and read-only separation | No connector readiness, ingestion lag, graph coverage or retention signal | Collapsed diagnostic details, redaction and coverage indicators |
| Engineering manager | Sees failures and service health | No validated impact, owner or resolution decision | One reviewed impact sentence with explicit unknowns and a timeline link |
| Recruiter | Can inspect a functioning product if authorized | The most distinctive private controls have no hosted representation | A short guided narrative and source links to denial, retry and verification tests |

## Journeys to test

Step counts are interaction estimates from the observed cart case, excluding login, scrolling, reading and network time. A selection counts as one change. Proposed counts are design goals.

| Question | Current journey | Proposed journey and measure |
|---|---|---|
| What is happening? | Zero actions to see Degraded, then reconcile aggregate and row | Zero actions for a one-line statement of affected service, window, numerator and denominator. Check accurate paraphrase |
| When did it start? | Evidence link → expand samples → inspect minute 6, two actions. Previous minute changes the whole view | Select the first-crossing marker, one action. Preserve the original cutoff and explain current versus historical state |
| Why is cart first? | Evidence → interpretation, two actions, then infer the relevant baseline | Expand 18.60 once. Show measurement, baseline, scale, runner-up and unavailable evidence. Ask whether the user mistakes it for probability |
| Is this the release? | Impossible in hosted replay | Compare exposed and unaffected revisions from one evidence packet, one or two actions. Require an explicit “insufficient data” outcome |
| What if everything looks quiet? | Select steady traffic, then Breaching only. The empty table states no service exceeds threshold | Keep filter visible, distinguish no breaches from missing telemetry and off-line data. Return to all services with one action |
| What if the request fails? | Retry becomes available. A quota error asks for a minute. Prior browser tests cover errors | Keep the selected minute, show failed retrieval time and safe retry timing. Show a copyable request ID only when available. Never display stale values as current |
| Can I act or share this? | No hosted mutation. A saved URL still requires authorized access. Private review uses separate credentials | Keep action controls out of the viewer. Offer a reviewed, redacted handoff or permission-safe demo only after approval |
| Did it recover safely? | View the local audit sequence under a separate operator workflow | Link outcome to approved proposal, receipt, observer window and rollback decision under the same authorization scope |

### Design constraints

Keep the compact layout. Put a single fact and the next check above progressively disclosed evidence. Preserve neutral colors, visible focus, keyboard time controls and the tabular equivalent of charts. Use text alongside status colors. On narrow screens keep the selected minute and case associated with results and place the caveat before long sample tables. A brief explanation of unseen future minutes is more useful than animation. Do not expose model controls, chat or recovery in the public-facing demonstration.

Compare the current UI with a paper or local prototype on matched tasks. Capture first correct interpretation, wrong attribution, number of actions, time, confidence and ability to recover after an error. Include keyboard, zoom and screen-reader users. Lighthouse 100 on the controlled replay page gives no estimate of human comprehension.

## Hiring signal

Representative first-party or employer-hosted job descriptions reviewed 12 December 2026. They are examples of work, not a statistically representative survey or assurance of a current opening. Several are senior positions. Use them to identify skills, not as evidence that the owner has senior operating experience.

| Role and hiring reference | Evidence to show now | Missing proof worth building |
|---|---|---|
| AI engineer · [Microsoft incident research](https://www.microsoft.com/en-us/research/publication/automatic-root-cause-analysis-via-large-language-models-for-cloud-incidents/%3Flang%3Dzh-cn) and [Apple ML, Hyderabad, 7 Dec 2026](https://jobs.apple.com/en-in/details/200697664-1052/machine-learning-engineer-sales-engineering?team=SFTWR) | Abstention, evidence verification, evaluation failures and clear limits on model authority | Blinded explanation usefulness at a fixed inference budget |
| Applied AI · [Anthropic Applied AI Architect, Mumbai](https://job-boards.greenhouse.io/anthropic/jobs/5424310008) | Map noisy evidence to a bounded decision and explain when an assistant adds no value | Observe a real workflow and turn feedback into a measurable success criterion |
| ML engineer · [Apple ML engineering](https://jobs.apple.com/en-in/details/200697664-1052/machine-learning-engineer-sales-engineering?team=SFTWR) | Sealed splits, comparative baselines, calibration and reproducible negative studies | Cross-system transfer, reference drift tests and independent evaluation |
| Software engineer · [Conviva distributed systems, Bengaluru](https://job-boards.greenhouse.io/conviva/jobs/8030484003) | Deterministic state transitions, concurrency and error boundaries | A small reproducible live workload with failure analysis |
| Backend engineer · [Conviva](https://job-boards.greenhouse.io/conviva/jobs/8030484003) and [SingleStore](https://job-boards.greenhouse.io/singlestore/jobs/7573638) | PostgreSQL identities, scoped access, idempotence and restore tests | Real ingestion backpressure, rejection and resource budgets |
| Full-stack · [Valerie Group, Bengaluru](https://jobs.ashbyhq.com/valerie-group/085f4876-2ab1-441d-8e05-b1249c3350a4/) and [Sarvam API Platform](https://jobs.ashbyhq.com/sarvam/be4e00ea-c63f-46d5-bff4-f024b9682132) | Functional UI, Python endpoint, URL state, accessibility and CI. Explain the React operator explorer separately from hosted JavaScript | Task-level usability evidence and an end-to-end trace across the boundary |
| DevOps · [BlueMatrix](https://jobs.lever.co/BlueMatrix/1d1e0ec9-2c36-409b-aae2-30678a654e0f) | Audited CI, isolated dependency groups, source checks and local rollback | Deploy-event provenance and controlled release recovery. No claim of live fleet experience |
| SRE · [Google SRE](https://www.google.com/about/careers/applications/jobs/results/98198838988153542-software-engineer-iii-site-reliability-engineering?hl=en-ZA&page=7) | Symptom detection, alert history, canary probes and independent observation | SLOs with denominators, runbook quality and realistic recovery drills |
| Platform engineering · [SingleStore](https://job-boards.greenhouse.io/singlestore/jobs/7573638) and [Hevo, Bengaluru](https://jobs.lever.co/hevodata/272ae17d-2b06-4b62-b596-e3687b0f744d?lever-source=employbl) | Scoped roles and repeatable experiments | A self-service instrumented example, cost envelope and identity lifecycle |
| Forward-deployed engineering · [OpenAI FDE](https://openai.com/careers/forward-deployed-engineer-%28fde%29-ai-infra-sf-san-francisco/) | Explain one customer's hypothetical decision, security constraints and trade-offs | Demonstrate discovery, adaptation, deployment and customer acceptance with permission |

### A three-minute authorized demonstration

- **0–30 seconds.** State the scope. A private reliability lab and a protected, read-only synthetic viewer. Ask which service to inspect and why.
- **30–90 seconds.** Compare the cart crossing and minute 7, show scaled ranking and distinguish an anomalous service from a confirmed cause. Switch to a quiet case.
- **90–135 seconds.** Open the [scoped replay tests](../../tests/test_preview.py) and [controlled restore test](../../tests/test_offline_loop.py). Explain why an expired decision, lost acknowledgement or broken audit chain matters. Do not show a production key, private terminal history or raw research output.
- **135–180 seconds.** Show the preregistered refusal criteria. Explain one failed hypothesis, the decision to leave defaults alone and what a realistic comparison would measure.

If the reviewer lacks access, use only material already cleared for that audience, such as a repository walkthrough where permitted or an owner-led demonstration. A future short recording of newly authored synthetic data needs its own release review. Do not grant access or distribute the protected link as a workaround.

**Résumé wording.** “Built a Python/PostgreSQL incident investigation lab with scoped access, reproducible diagnostic comparisons and human-authorized recovery tests. Deployed a protected synthetic replay with browser and recovery checks in CI.” Use only if the owner can explain and substantiate personal contributions. Disclose assistance when appropriate. Avoid customer impact, production-scale operation, autonomous remediation or unqualified accuracy claims.

**Interview prompts.** Why store two clocks? How does a stale grant fail? What survives a lost worker acknowledgement? Why can a correct ranking still be unsafe? How could a common drift correction hide real damage? What does a green accessibility audit leave open? Which additional data would change a no-action decision?
