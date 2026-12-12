# Cross-architecture replication and complete product experience

Approved by the owner on 13 December 2026 IST from PR #17 at
`963a5066e3ebefa6b7fd3f0eb1c1b6f23b333bf2`. Isolated read-only research,
local operator improvements, external reader kit and protected demo using
only already published measurements. No recovery, pilot, new public endpoint,
paid service, model or export of restricted data. Retain previous gates and
the [single-bin result](../diagnostics/RESULTS.md).

## XR1 · preregistration before generating cases

Question: can request-local excess time identify faults under overlap,
repeated visits and unobserved waiting? Use real loopback HTTP orders.
Measure the in-process component graph with private OpenTelemetry providers
and explicit parent links. The client serializes requests. Only parallel or
queued handlers overlap. Verify telemetry delivery after a real Prometheus
restart with the accepted fresh-up barrier and a scrape of the new workload
counts. Use no hosted load. These are controlled waits and interventions,
not independently deployed production services.

Development uses a small chain wiring check. Validation uses sequential fan-out
only. Freeze then draw a single sealed schedule with two independently shuffled
replicates of each architecture × family cell. Each case uses eight baseline v1
orders, eight post-switch orders with four v2 and four control orders balanced
in consecutive pairs. Different fresh random timings per case. Do not use
sealed results to select thresholds. No reuse of PR #17 cases. Baseline and
post-switch interventions are controller decisions. Admit by arrival cutoff.
Give the analysis process only time-bounded span records, exposure and switch
clock. No environment, plan, filenames, family names, topology or answer labels
in the diagnostic payload. Freeze first decisions before exposing delayed
versions. Use separate signed plans and offline adjudication. This is software
separation on a single operator's host.

| Architecture | Routing from the checkout component |
|---|---|
| Chain | pricing then its stock child |
| Fan | pricing and stock sequentially as siblings |
| Diamond | two branches visit the same downstream cache |
| Parallel | two overlapping branches with a join |
| Queue | single-worker execution with queue waiting outside worker spans |

Every graph has a gateway and checkout. Derive edges only from captured
relationships. The last three architectures are absent from development and
validation. In diamond, target the common cache instead of stock for the
downstream interventions. Keep the same control logic for all graphs.

| Family | Intervention | First target |
|---|---|---|
| release | v2 lookup penalty 60–85 ms | checkout release |
| dependency | downstream wait 30–48 ms near rollout | downstream |
| coincident | downstream penalty 60–85 ms only on v2 requests | downstream, no release |
| dual | gateway and downstream each wait 30–48 ms | hold, recover both in top two |
| partial | drop one in four entire post-switch traces during downstream wait | hold |
| missing | remove downstream spans during checkout regression | hold |
| delayed | withhold downstream spans, deliver later in reverse order | hold then release |
| skew | shift downstream event clocks by 100 ms during degradation | hold |
| drift | small duration bias across services without real impairment | quiet |
| offset | stable elevated baseline plus v2 wait | release |
| contention | shared resource wait outside child spans, both revisions | hold |
| weak | 12–20 ms local pricing impairment | pricing |
| noisy | isolated short outlier | quiet |
| healthy | unchanged | quiet |
| overlap | gateway plus v2 penalty | hold, recover both in top two |

Development and validation use only healthy, release and dependency. In the
sealed portion the difficult combined faults and trace defects are unseen.
Total 150 first cuts plus 10 later versions. Count every incomplete, weak,
ambiguous and misdiagnosed trial. Do not score subsequent versions as first
successes. Keep acquisition errors and stop rather than replay sealed work.

## XR2 · decision rules, uncertainty and gates

Use the earlier 25 ms median increase threshold on matched service or
exposure aggregates. Compare P2 standardized deviation, earliest span crossing,
the PR #17 exclusive subtraction generalized by summing direct children,
and an exploration subtracting their interval union. Compare per-request
service totals, including repeated visits. Rank all observed candidates by
positive median excess with time contrast by revision also available to the
hybrid. Missing ranks receive zero reciprocal credit. The earlier chain-only
implementation cannot directly accept a varying graph. Treat these as
explicit adaptations. The hybrid withholds a single lead on incomplete
or invalid traces, concurrent distinct excesses or a weak signal. A release
lead requires v2 checkout excess versus v1. Do not consult the fault plan.
No automatic promotion or change to served diagnosis.

PR #17 produced uniform votes on complete, easy, single-fault examples.
Predefine qualitative strata using completeness, time validity, local
signal separation, reference elevation (≥25 ms) and competing evidence.
Strong requires a single ≥25 ms local signal, ≥15 ms margin, valid complete
links and no reference shift. Other issued leads are limited. Hold or quiet
otherwise. Report risk against coverage for strong only and all issued,
including wrong confident leads, false holds, and distribution offsets.
Do not interpret these tiers or raw agreement as probabilities. Require
at least 30 independent calibration examples per populated tier, a disjoint
fit set, both errors and successes, and representative incident coverage
before using reliability diagrams, Brier or ECE. This study can reject
confidence claims but cannot certify them.

Report pooled and per-graph and family outcomes. Detection precision and
recall use all non-control interventions including weak ones. Count top-1,
top-2 and MRR over all six resolvable families. Count positive coverage,
selective error, required and incorrect holds, both-fault retrieval, exposure
precision, isolated and all-penalty recall, false release attribution without
a penalty, completeness, switch-to-decision and computation latency, RSS,
CPU, storage and signed restoration. Use descriptive 95% Wilson intervals.
Paired designs share one implementation and timing. No independent validation.

**Exploratory success gates** require ≥90% detection precision and recall,
≥90% eligible top-1 and positive coverage, ≥90% isolated release precision
and recall, ≤5% selective risk, zero coincidental release leads, all required
holds and late recoveries, all monitoring restart probes and signed replays.
A failed study stays isolated. Tests and reports may ship with negative
findings. No in-sample adjustments, rescoring or deployment of this algorithm.

## XR3–4 · operational scope and budget

Require a bounded read-only external qualification package with provider
changes outside AEGIS. Require local journey checks, recorded versus synthetic
labels, reference resolution, exports, failure handling, keyboard/mobile and
theme checks. Preserve seven-file protected hosting and preview-before-promotion
with source comparison, authorized rendering, domain denial and rollback.
Rehearse respondent compatibility without humans. Retain the graph quarantine.

One serial study, one monitoring process and at most two branch workers.
Cap each split at 15 minutes, process tree below 2 GiB, scratch below 1 GiB,
disk reserve over 10 GiB. Stop at two consecutive macOS availability samples
below 10% or swap increase above 768 MiB. No new Grafana install or model.
Check signed cut restoration and remove verification scratch. Use owner-only
storage and existing 30-day access and deletion policy.

### Pre-seal denominator clarification · 13 December 2026

Before drawing sealed cases, correct the prose count of “six resolvable
families” above to **five**. The unchanged table lists release, dependency,
coincident, offset and weak. Across 150 first windows this gives 50 eligible
single-source cases, 70 mandatory holds and 30 quiet controls. Every case
remains in its original family. The measurable gate uses correct issued leads
for eligible top-1. Unthresholded order statistics are additional comparisons.
The exposure contrast is added only to the union hybrid. Count evidence with
all expected arrivals and valid timing separately from raw admitted counts.
