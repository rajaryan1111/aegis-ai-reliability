# Industry integration and workspace acceptance

12 December 2026 · [Protocol](README.md) and [responder plan](../responders/PROTOCOL.md) at `6d57117` · fresh measured capture at `3085b81` · [runbook](../../../docs/INTEGRATION.md)

## What the evidence establishes

One controlled run served 352 orders through the real HTTP chain, with 1,056 server spans counted by the SDK. At the original 11 cutoffs the reader received 1,024 spans. Two cases each withheld 16 inventory spans. One case later delivered them in reverse event order. The other retained the gap. Both the original and updated decisions reproduced. All 12 versions matched their signed digests in a new process, including after the presentation fixes. The earlier PR #14 benchmark was not rerun.

| Condition | First-cut outcome | Evidence or withheld claim |
|---|---|---|
| v2 blocking lookup | Checkout release candidate | v1/v2 medians 0.79/79.51 ms. Inventory had zero errors. |
| Inventory unavailable near rollout | Shared dependency | Both versions failed 8/8, inventory 16/16. |
| Missing inventory | Abstain | 80/96 spans. Missing recording and trace evidence. |
| Healthy | No incident | Both checkout medians 0.50 ms. |
| Cascading inventory failure | Shared dependency | Both versions failed 8/8. Medians 59.90/59.99 ms. |
| Delayed and reordered | Abstain | 80/96 at first cut. Late 16 arrived after it with earlier event times. At 96/96 the second decision supported checkout. |
| Noisy control | No incident | Medians 0.63/0.64 ms despite two outlying waits. |
| Wrong revision | Abstain | Source calls succeeded, but the release said v9 and the observations showed v2. |
| Incomplete deployment | Abstain | No confirmed status. |
| Unavailable monitoring endpoint | Abstain | HTTP 503, bounded retry exhausted. |
| Stale monitoring | Abstain | Observations older than the freshness limit. |

All 11 expected first outcomes matched. Three eligible leads were localized correctly, both controls withheld any lead and all six required first-cut abstentions occurred. There were zero release leads on the ten first cuts where one was unsupported, including engineered cases with a hidden v2 wait. The one late decision recovered as planned. These are single examples per designed condition. They do not estimate production performance or calibrated confidence.

**Source boundary.** AEGIS used actual HTTP clients, the Prometheus range-response format and GitHub deployment/status formats against owned loopback peers. The gauges came from the same running application spans. There was no separate Prometheus installation, GitHub deployment creation or independent Grafana server. A read-only live query of the actual repository found no deployment record. Positive GitHub metadata was simulated. A separate configured CLI exercise verified setup, connection check, collect, offline reconstruction, the expected Grafana time range and a 375 px rendering with no invented trace relationships. The Grafana link was checked without visiting an external dashboard. Earlier devices, customer telemetry and remote write authority were excluded.

## Operator journeys and value

Chrome inspected 12 decisions, 1,162 rendered row appearances, 22 observed edge entries, 11 deployment entries and 24 earlier-symptom links. Counts include repeated data in later versions. All seven supported question types linked the expected references. Four unsupported, unsafe or malformed prompts declined, with no network activity during questioning. This verifies template routing and citations. It does not validate general language understanding.

| Task after selecting the case | PR #14 workflow | New observed action count | Automated interaction time |
|---|---|---:|---:|
| Check both provider statuses | Unavailable | 1 | 30 ms |
| Inspect next-check evidence | 1 action | 1 | 85 ms |
| Find a dependency decision by text | Manual selection only | 3 | 137 ms |
| Download an investigation | 1 action | 1 | 43 ms |

Counts exclude authentication, reading, scrolling and browser startup. The old path is a source and browser workflow comparison, without a timed historical control. The final automated run timed interactions, assertions and browser overhead. No claim of reduced human steps, response time, downtime or cost. The provider state, paired observations and deployment metadata are available together without manually copying them into the report. This is a workflow capability. Its value to a team remains unmeasured.

The broader keyboard regression on an integration packet exposed a hidden first link inside a collapsed source disclosure, then a missing programmatic label in the closed question form. Both were corrected without changing the evidence or scoring. The final earlier and new browser checks passed. Light desktop and dark mobile each sampled 27 controls, minimum border contrast 3.70 and 4.51, zero missing labels or references, visible focus and no page overflow. Also checked 320 px width, access denial, retry after simulated offline failure, locking, evidence lookup, text export and the live-to-recorded transition. No assistive-technology user or independent usability study.

### Heuristic review, no participants

- A junior developer can use setup guidance, the first check and question presets. Preparing upstream recording rules still requires monitoring expertise.
- An SRE can inspect exact event and arrival clocks and match a change to recorded labels. Aggregates cannot establish request lineage.
- An engineering manager can export the evidence and explicit limits, but the record does not measure customer impact or money.
- A recruiter can follow one command-driven scenario and its counterexample. The protected synthetic viewer remains a different experience.

## Responder rehearsal

The [toolkit](../responders/README.md) used first versions of the fresh release, shared failure and missing-data cases. Each of 18 schedules crossed three views with three cases, 54 assigned software tasks. Each view had 18 tasks and every case/view pair appeared six times. The evaluator counted all nine deliberately invalid inputs, nine timeouts and nine unsafe choices. Automated choices and times were scripted. No one participated, no workload ratings exist and no between-arm advantage was estimated. Human enrollment requires separate authorization, consent, a trusted coordinator and independent rubric review.

A future authorized pilot could compare first correct evidence-supported checks with the team's chart and change checklist. Record eligible tasks, integration setup effort, incorrect attribution, abstention, harmful recommendations, handoff quality, responder difficulty and maintenance cost. Apply the capped-time rule, retain mistakes, use blinded adjudication and stratify by prior experience. Establish sufficient independent cases before any benefits claim.

## System measurement

One unprivileged 8 GiB M3 session ran the HTTP services, source peer, SDK, local authenticated viewer, sampler, Node driver and installed Chrome. A 250 ms target sampling period yielded 79 process-tree samples, up to ten processes. Wall time was **22.432 s**, maximum summed RSS **817,004,544 bytes (779.16 MiB)**, sampled CPU **4.73 core-seconds (21.09% of one core on average)**. Temporary browser files peaked at **6,837,219 logical bytes**. The archive was 298,583 bytes before the system record and 374,187 after grading and rehearsal, plus a separate 32-byte key. Host swap fell from 5,166.25 to 5,158.25 MiB. Free disk at workload completion was 84.24 GiB. No additional paid service or billing change, ₹0.

This includes the live collection screen through recorded state. It excludes package installation, later standalone tests and analysis. The measurement sums RSS, which can double-count shared pages. Sampling may miss short processes, CPU between samples, detached children or short peaks. It does not measure total host consumption or dashboard performance on an unrelated device. The narrower Python-only interval was 19.367 s, 1.808 CPU seconds and 32,669,696 peak bytes. Comparing that worker to the whole browser session as a historical regression would be invalid.

Private receipt SHA-256 was `fecc630314148bf90771e93d7571ea6e9112894057eb0e560282f4997b506709`. Checked file modes, time order, original prefix equality, raw arrival eligibility, earlier-only links and all citation references. No runtime record, code file containing an access grant, direct deployment URL or credential is published. Later changes were a numeric variable rename to avoid a static false positive and the two browser corrections. The captured diagnostic logic and protocol stayed fixed.

## Assessment and stop conditions

[Original rubric](../../../docs/strategy/README.md) and [previous scores](../controlled/RESULTS.md#assessment-against-the-original-rubrics) remain applicable. Retain all engineering scores, **8.9 overall**. Integration readiness stays at **5/10 (1+2+1+1)**. The API clients and test evidence are stronger, but an independently operated monitoring source and revocable team access are missing. Keep all other product scores unchanged. No new adopter, field evidence or supported operations level was demonstrated.

1. Restore authorized read access to verify the protected deployment, then qualify the adapters against an authorized real monitoring stack and independent deployment history.
2. With separate approval, run the blinded feasibility block with consenting humans and independent adjudication.
3. Require operational identity, source revocation, off-device recovery and retention gates before a pilot. Any governed recovery expansion requires its own authorization.

No later milestone or production release was started.
