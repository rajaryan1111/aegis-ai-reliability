# When a correct ranking is not a safe decision

13 December 2026 IST · controlled replication · **failed decision gates**.
[Protocol](PROTOCOL.md) at `68948cb`, executable freeze and denominator
clarification at `e63f1b2`. The experimental decision rule remains offline.
The [earlier result](../diagnostics/RESULTS.md) stands in its original setting.

## What changed across architectures

The earlier 28/28 motivated a transfer test. We captured 2,400 real loopback
HTTP orders, eight reference and eight comparison per case, from 150 fresh
cases. Components ran inside one process with OpenTelemetry spans. A separate
process received observations admitted at the cutoff, clocks and exposure.
Adjudication used a separate signed plan. Two shuffled repetitions per cell
share one machine, implementation and controller. This measures controlled
transport across call graphs, without independent replication.

Both direct child subtraction and subtracting the union of child intervals
ranked the correct component first in **50/50** resolvable cases. Ranking
alone hides 10 missed incidents. Only **40/50** eligible cases received a
correct lead. Every shared wait outside the child spans was assigned to
checkout. Its exclusive time included unobserved blocking. More complete
traces of the same calls would still lack the origin of the wait.

| Graph | First decision | P2 top 1 / top 2 counts | Earliest top 1 / top 2 | Subtraction and union, each top 1 | Correct lead | Required holds | Both faults |
|---|---|---|---|---|---|---|---|
| Chain | 26/30 | 2 / 4 | 0 / 4 | 10/10 | 8/10 | 12/14 | 4/4 |
| Sequential fan | 26/30 | 2 / 5 | 0 / 4 | 10/10 | 8/10 | 12/14 | 4/4 |
| Shared cache | 26/30 | 2 / 4 | 0 / 4 | 10/10 | 8/10 | 12/14 | 4/4 |
| Parallel | 26/30 | 2 / 5 | 0 / 4 | 10/10 | 8/10 | 12/14 | 4/4 |
| Queued | 26/30 | 0 / 4 | 0 / 4 | 10/10 | 8/10 | 12/14 | 4/4 |

P2 and earliest counts also use ten eligible cases per graph. Pooled
top 1, top 2 and mean reciprocal rank were 8/50, 22/50 and 0.480 for P2,
0/50, 20/50 and 0.383 for temporal order and 50/50, 50/50 and 1.000
for each exclusive method. Intervals overlap for the two exclusive methods.
The study found no incremental ranking benefit for interval union. The
three held-out graphs yielded 78/90 correct decisions and 24/30 correct
eligible leads. Development chain and validation fan were separate three-case
wiring checks, each 3/3. Neither entered the sealed scores.

## All first decisions

| Family | Correct | Observed action or failure |
|---|---|---|
| Release | 10/10 | v2 lead |
| Dependency | 10/10 | downstream lead near rollout |
| Coincident | 10/10 | v2-only downstream wait localized to child |
| Dual | 10/10 | hold, both detected in first two |
| Partial sampling | 10/10 | hold |
| Missing child | 10/10 | hold |
| Delayed | 10/10 | hold, then 10/10 release leads after reverse delivery |
| Clock skew | 10/10 | hold |
| Common drift | 10/10 | quiet |
| Elevated reference | 10/10 | v2 lead with limited evidence |
| Contention | **0/10** | unsupported checkout lead on shared wait |
| Weak | **0/10** | 12–20 ms pricing delay below 25 ms trigger, quiet |
| Noisy control | 10/10 | quiet |
| Healthy | 10/10 | quiet |
| Overlapping faults | 10/10 | hold, both detected in first two |

No second decision replaces a first one. Dual and overlapping interventions
put both targets above threshold and in the top two in **20/20**. The ten
reordered updates are scored separately. Trace loss, skew and drift were
controlled transformations of captured observations. The 120 first windows
from families absent in the wiring checks yielded 100 correct dispositions.

## Gate accounting

Descriptive 95% Wilson intervals are conditional on this design. Repeated
trials share code and correlated timing. A family result of 10/10 spans
72.2–100% and 0/10 spans 0–27.8%. A graph result of 26/30 spans
70.3–94.7%. These intervals cannot establish field performance.

| Measure | Count | Interval, % | Gate |
|---|---:|---:|---|
| First disposition | 130/150 | 80.3–91.2 | descriptive |
| Detection precision | 110/110 | 96.6–100 | pass |
| Detection recall | 110/120 | 85.3–95.4 | pass on point estimate |
| Raw exclusive top 1 | 50/50 | 92.9–100 | descriptive |
| Correct issued top 1 and eligible coverage | 40/50 | 67.0–88.8 | both fail ≥90% |
| Any lead on an incident | 50/120 | 33.2–50.6 | includes errors |
| Incorrect issued leads | 10/50 | 11.2–33.0 | fail ≤5% |
| Required holds | 60/70 | 75.7–92.1 | fail all required |
| Incorrect holds on eligible cases | 0/50 | 0–7.1 | ten false quiets separate |
| Release precision and isolated recall | 20/20 each | 83.9–100 | pass |
| All checkout penalties with release lead | 20/50 | 27.6–53.8 | includes missing, delayed and overlap |
| False release with no checkout penalty | 0/100 | 0–3.7 | pass |
| Complete valid traces | 110/150 | 65.7–79.8 | descriptive |

Release comparisons use controlled v1/v2 behavior and matched observations.
No conclusion about actual customer deployments follows. The release label
is an investigative lead. Exposure on its own is insufficient.

## Evidence strength failed to order risk

| Selection | Incident coverage | Wrong among leads | 95% interval on risk |
|---|---:|---:|---:|
| Strong only | 40/120 | 10/40 | 14.2–40.2% |
| Strong and limited | 50/120 | 10/50 | 11.2–33.0% |
| Limited subset | 10/120 | 0/10 | 0–27.8% |

The prior one-bin result reflected unanimous votes in simple complete cases.
Introducing reference elevation, separation, coverage and conflicts split the
sample. All ten elevated references were flagged, and all ten limited leads
were correct. All ten incorrect leads were strong. Restricting the output to
strong leads reduced coverage and increased measured risk. The limited tier
has ten observations, zero errors and no disjoint fit sample. Probability
calibration, ECE, Brier scores and reliability diagrams fail the preregistered
prerequisites. No tier is presented to operators as confidence.

## Integrity and operating cost

- 10,560 offered spans, 10,280 admitted at first cutoff. All **160/160**
  signed versions and both separate three-case checks restored with exact
  agreement. After sealing, explicit handling of absent typed baselines and
  span contexts was added. The archived inputs, decisions, timings and signed
  aggregates reproduced byte-equivalent values. No thresholds were changed.
- Median switch to decision 340.138 ms, p95 806.273 ms, including eight
  requests. Computation with process communication 0.633 ms median and
  2.063 ms p95. This excludes the final signature write.
- Two official Prometheus restart checks passed. Fresh readiness took 5.446
  and 5.575 s. The updated counts appeared after 214 and 107 ms respectively.
  This checked monitoring recovery separately from the span-based diagnosis.
- 78.30 s measured, 39 process-tree samples, peak 139.8 MiB RSS, at most four
  processes, peak sampled CPU counter 3.79 core-seconds. Short-lived workers
  may fall between samples. macOS pressure free 29–40%, swap never exceeded
  start, ≥81.8 GiB free disk. Sampled scratch peaked at 85,635 bytes. Signed
  sealed files occupied 556,273 logical bytes. These short measurements do
  not replace the [sustained workload](../stack/RESULTS.md).

**Decision.** Preserve the four failed gates. Keep the current served
investigator. Before considering recovery, test explicit queue and resource
wait evidence plus a safe weak-signal policy on a separately approved fresh
design. No new recovery capability was added.
