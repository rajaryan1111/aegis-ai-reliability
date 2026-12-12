# What distinguishes a release regression from a coincident change?

13 December 2026 IST · [Approval and gates](PROTOCOL.md) · [Reproduction](README.md)
· [Review two decisions](../../../docs/STACK.md#compare-two-recorded-decisions)

The local gates passed for the accepted investigation engine. The new ranker
remains offline. [RS2](../stack/RESULTS.md) still missed a release immediately
after restart, with 11/12 first decisions and no release leads. No old case
was relabeled, opened for tuning or pooled with this run.

## Which denominator answers the question?

A single diagnosis was justified in 28 of 44 disturbed windows. AEGIS issued
28 correct leads, including 12 for isolated release regressions. Of all 24
windows with an injected v2 penalty, it named the release at the first cutoff
in 12. The other 12 had a second fault or incomplete evidence. All 36 cases
without an injected revision penalty avoided a release claim. The near-rollout
controls include shared dependencies and inventory delays correlated with v2.
A lead identifies what to investigate first. No observational result proves
causality.

[Preregistration](PROTOCOL.md) at `3f4e8fe`, then development checks and one
disjoint validation batch of 15 cases plus a late cutoff. Freeze `df514cd`
before the four sealed shuffled batches. The controller ran 1,920 fresh orders
through gateway, checkout and inventory. It measured 5,760 OTel server spans,
5,632 admitted at first cutoffs, and 64 restored decisions with citations.
Each switch, outcome and injected delay came from the owned HTTP controller.
The inference path received only the observed prefix and local change record.
A separate process joined labels to sealed decisions. This is single-operator
procedural blinding on one computer. The Prometheus gauges summarize those
same spans. No independent second measurement or new external deployment.

| First-cut metric | Count | Descriptive 95% Wilson interval |
|---|---:|---:|
| Correct disposition and lead | 60/60 | 94.0–100% |
| Detection precision and recall, each | 44/44 | 92.0–100% |
| Eligible coverage and correct localization, each | 28/28 | 87.9–100% |
| Leads per disturbed window | 28/44 | 48.9–76.2% |
| Selective error and incorrect eligible holds, each | 0/28 | 0–12.1% |
| Release precision and isolated recall, each | 12/12 | 75.7–100% |
| Release recall across all injected v2 penalties | 12/24 | 31.4–68.6% |
| Release claims outside isolated positive class | 0/48 | 0–7.4% |
| Release claims without a v2 penalty | 0/36 | 0–9.6% |
| Required holds | 16/16 | 80.6–100% |
| Late recoveries, separately | 4/4 | 51.0–100% |
| Reproducible versions and resolved answer references | 64/64 | 94.3–100% |

Each family has four replications. Each 4/4 row below has a 51.0–100%
interval. Shared code, timing and intervention design weaken independence.
These intervals do not measure transfer to other systems.

| Family | First decision | Correct |
|---|---|---:|
| Revision penalty | Inspect checkout v2 | 4/4 |
| Restart before exposure | Inspect checkout v2 | 4/4 |
| Elevated baseline plus release | Inspect checkout v2 | 4/4 |
| Shared dependency | Inspect inventory | 4/4 |
| Cascading failure | Inspect inventory | 4/4 |
| Gradual degradation | Inspect inventory | 4/4 |
| Local service | Inspect gateway | 4/4 |
| Dual impairment | Withhold single lead | 4/4 |
| Missing spans | Withhold | 4/4 |
| Delayed exporter and traces | Withhold | 4/4 |
| Inventory delay restricted to v2 | Withhold | 4/4 |
| Quiet | No incident | 4/4 |
| Occasional noise | No incident | 4/4 |
| Small shared drift | No incident | 4/4 |
| Elevated stable reference | No incident | 4/4 |

## What did topology add?

The observed graph had two links at 56 cutoffs and one at eight incomplete
cutoffs. The exclusive comparator checks nested trace integrity and subtracts
each linked child's duration from its parent per request before comparing
medians. It also considers excess errors. This distinguishes time spent waiting
downstream from local work. The accepted engine additionally checks deployment
timing, balanced control exposure, shared impairment, freshness and source
agreement. Only that engine emits a lead or withholds one.

| Service ranking on 28 eligible windows, three candidates | Top 1 | Top 2 | MRR |
|---|---:|---:|---:|
| P2 standardized deviation | 5/28 | 16/28 | .518 |
| First event-time crossing | 4/28 | 16/28 | .500 |
| Linked exclusive excess | 28/28 | 28/28 | 1.000 |

Top-1 intervals are 7.9–35.6%, 5.7–31.5% and 87.9–100% respectively.
Both 16/28 results span 39.1–73.5%. Parent spans can start before a child
that ultimately makes them slow. In 4/4 dual cases the offline top two
contained both checkout and inventory. This tiny chain does not test arbitrary
fan-out, overlap or a changing service graph. Production ranking is unchanged.

The exploratory high-reference flag identified 8/8 elevated windows. The
small shared shift flag identified 4/4 designed drifts. Neither fired in
40 other complete windows. Eight incomplete first cuts lacked the linked data
for those flags. Four chronological subsets agreed on the same leader in all
28 eligible windows. The agreement proxy gave Brier 0 and ECE 0, with bin
counts 0, 0, 0, 28. Only one bin was populated and every example was correct.
This does **not** establish calibration. Preserve the earlier failed shift gate.

## Timing, continuity and resources

The fresh-up barrier passed across four restarts in 5.94–10.99 seconds.
All four delayed publications delivered readings. Later reversed inventory
delivery changed the signed cut from 80 to 96 spans in each case. Across 44
disturbances, median / p95 times were 0.143 / 71.345 ms to the event-time onset
proxy, 1,981.17 / 2,988.19 ms to a written decision and 8.52 / 14.58 ms
for projection and persistence. The proxy is a retrospective span start.
The controller waits for a fixed batch. Only the written time includes that
wait and observation collection.

The 178.86-second diagnostic run sampled the process tree 88 times. Peak RSS
125.30 MiB, 8.39 sampled core-seconds, 431,939 peak scratch bytes, minimum
macOS availability indicator 27%, free disk at least 82.39 GiB. A separate
credential run peaked at 125.59 MiB. A separate 3.09-second signed viewer,
Chrome and Node check observed 879.72 MiB peak RSS, 2.57 sampled core-seconds
and 6,830,612 peak browser temporary bytes in 12 samples. Sampling can miss
bursts and count shared pages twice. The previous 30-minute uncredentialed run
remains historical. No new long-duration credential or multi-tenant claim.

## Access and operator review

A separately configured local bearer authority allowed one exact range read
against real Prometheus. Initial, rotated, recovered and moved endpoints each
returned four service/revision groups. Revoked, expired and insufficient grants
failed on the first request. Loose file permissions and an untrusted TLS peer
blocked HTTP delivery. A write received 405. A redirect was rejected, 429
stopped at one attempt and a transient 503 used two. Offline failed safely.
Earlier history was refused under a changed source ID. Four successful queries
reached Prometheus and no test bearer appeared in saved inputs. This authority
shares a host and process with the harness. It grants no provider-side guarantee.

The [comparison workflow](../../../docs/STACK.md#compare-two-recorded-decisions)
used a fresh unscored recording. From case 3, preserving cases 2 and 1 changed
from four actions and two files to selecting 2, opening the comparison and
exporting one file. Browser checks verified both evidence namespaces,
incomplete-window handling, keyboard and mobile layouts, offline clearing,
54 supported responses and 27 refusals. The revision question had been
declined previously. No model, new data store, background service or remote
question traffic. These measurements are automated. They establish no human
speedup. The existing responder dry run exercised 18 schedules and 54 tasks.
See the [recruitment brief](../responders/RECRUITMENT.md).

The protected synthetic demo stays separate from private local recordings.
No new hosting, release permission, privileged recovery or real participant.
Keep the prior engineering and product scores. Independent source administration,
diverse incidents, calibration and human outcomes remain open.
