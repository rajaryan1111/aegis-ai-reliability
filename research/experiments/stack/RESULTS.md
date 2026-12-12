# Real-stack qualification · 12–13 December 2026 IST

[Approval and preregistration](PROTOCOL.md) · [Targeted follow-up](RECOVERY.md) ·
[Run the demonstration](../../../docs/STACK.md) · [Prior compatible-server study](../integration/RESULTS.md)

**Decision.** Accept the verified local paths and readiness fix for controlled use.
The original diagnostic experiment missed one required localization. It remains a
negative result. No algorithm promotion, external validation claim or hosted
release follows from this work.

## Vendor boundary

All observations below are from the owned Apple Silicon host and project. The
native archives matched the SHA-256 values in the [setup block](../../../docs/STACK.md#native-lab-setup).
These were official Darwin arm64 binaries. No containers, paid services, global
installation, model download or public workload. The graph quarantine remains.

**Prometheus 3.17.0.** A bearer-protected loopback exporter served four absolute
gauges from measured spans for each source service and revision, plus a separate
cumulative order counter. The read API was loopback-only without HTTP credentials.
Production Prometheus authentication and credential rotation remain unqualified.
A 500 ms scrape and one-second [range evaluation](https://prometheus.io/docs/prometheus/latest/querying/api/)
mapped shop.gateway, shop.checkout and shop.inventory to canonical service names.
A successful instant query, a [counter reset](https://prometheus.io/docs/prometheus/latest/querying/functions/#resets)
and historical range retrieval were observed. Repeated evaluations use the source
observation timestamp for identity. These gauges and spans share one measurement path.

A separate boundary check exercised an actual 503 query timeout, stale source
timestamps, an empty instant vector after removal, a missing range and a partial
service set. An instruction-like malformed revision was rejected. A 52-series
response exceeded the client cap of 48. A 68-sample payload exceeded the server
limit of 64, changed up to zero and recovered to one after correction. The server
limited concurrency to two, samples per query to 20,000 and scrape size to 32 KB.
The adapter limits responses to 256 KiB and 121 evaluation steps. A 429 or
explicit Retry-After stops retries. Ordinary transient failures get at most
two attempts. Redirect, denial, timeout, duplicate and oversized response tests
used deterministic HTTP peers. No external service was deliberately throttled.

**GitHub.** The owned repository initially had no deployments. A separate
operator used the official [deployments](https://docs.github.com/en/rest/deployments/deployments)
and [status](https://docs.github.com/en/rest/deployments/statuses) APIs. The
operator staged separate checkout processes from the accepted Git archive
`72db97249b653cae5a9fb28108a404c1d8e9347f` in transient, non-production
`aegis-checkout-local`. The first v2 canary failed a real inventory health
check. A second process passed and served controlled slow-v2 and shared-error
orders. The operator marked it inactive after shutdown. Configuration and
delay were experimental. The two attempts used the same source revision.

The read-only adapter retrieved two distinct IDs, the immutable SHA as ref
and monitored revision, environment, service, creation and outcome clocks.
The recorded failure was at 18:22:32 UTC, success at 18:22:44 and inactive
at 18:23:04 on 12 December. Both v1 and the SHA label occurred in the data.
Each of two one-record API pages returned a distinct ID. Rate headers showed
52 of 60 remaining on a public read. The authenticated operator had its own
separate allowance. The adapter rejects unexpected additional pages at its
100-record boundary, limits in-window deployments to five and never follows a
provider-supplied next URL. Actual historical reads returned missing at the
second creation before success and inactive after shutdown. Duplicate handling
was tested by fixture. No synthetic statuses were written to the repository.

The first signed aggregate associated higher matching revision medians
(45.276 vs 0.583 ms across windows). The second contained eight errors in
20 recent observations per service. Both withheld a causal lead. The latter
range includes earlier traffic. The 45.276 ms value is a median of gauge
observations including healthy samples, not a per-request latency estimate.
No remote status was substituted for the precisely timed local switch in RS2.

**Grafana OSS 13.4.0.** [Provisioned](https://grafana.com/docs/grafana/latest/administration/provisioning/)
the dashboard against a copy of the deployment trial's Prometheus TSDB, using
the same local endpoint and the signed AEGIS interval. A real Chrome keyboard
activation opened the dashboard. The [service variable](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/create-dashboard-url-variables/)
was shop.checkout. Both data-source requests preserved the epoch-millisecond
interval 18:22:32–18:22:51 UTC despite an Asia/Kolkata browser. Each returned
two frames and nine populated values. No viewer referrer crossed origins.
Anonymous dashboard API 401, local login 200, unknown UID 404, existing
dashboard and data-source health 200. This was a local admin profile only.
Grafana logged a Darwin /proc warning. Empty plugin and alerting provisioning
folders were added for the walkthrough. No remote Grafana permissions tested.

## RS2 first decisions

Frozen at `81a6684`. The case order was shuffled. The diagnostic path saw only
ordinal IDs, timestamps, source records and signed as-of cuts. Fault controls
and expected outcomes stayed with the controller and offline scorer. One
observation per condition cannot estimate field accuracy.

| Condition | Expected | Observed | P2 top service |
|---|---|---|---|
| Healthy | Healthy | Healthy | Gateway |
| Isolated checkout regression | Checkout | **Abstained, missing scrape** | Gateway |
| Inventory outage near rollout | Inventory | Inventory | Checkout |
| Cascading failure | Inventory | Inventory | Checkout |
| Gradual inventory degradation | Inventory | Inventory | Gateway |
| Missing inventory | Abstain | Abstained | Gateway |
| Delayed inventory | Abstain | Abstained | Gateway |
| Missing switch record | Abstain | Abstained | Gateway |
| Monitoring unavailable | Abstain | Abstained | Gateway |
| Competing failures | Abstain | Abstained | Checkout |
| Two latency spikes | Healthy | Healthy | Gateway |
| Elevated stable distribution | Healthy | Healthy | Inventory |

- 384 genuine HTTP orders and 1,152 server spans generated. First cuts admitted
  1,120 spans. Two cuts each lacked 16 inventory spans. Ten of 12 had complete
  monitoring status. All 13 signed versions verified in a fresh process.
- Nine of nine designed disturbances crossed the symptom gate. Three controls
  remained quiet. Eleven of 12 initial dispositions matched, including five of
  five required holds. Three of four eligible localizations were correct versus
  zero of four for P2 rank alone. The rank is not an attribution policy.
- No release accusations in 11 negative cases. No unsupported first leads.
  The isolated release itself was missed. Zero release claims on first cuts
  prevents any inference of high precision. Delayed delivery separately restored
  80 to 96 spans and correctly identified checkout on the second version.
- Median switch-to-written decision was 2,721 ms across the nine disturbances,
  2,256 ms across all 12 initial cuts. Median projection and persistence took
  6.61 ms. The earliest affected request timestamp is retrospective. No
  continuous alert-delivery latency or human diagnosis time was measured.

### Failure retained and resolved at the boundary

The original scorer returned nonzero. The first post-outage release received
zero rows. Prometheus had reopened historical data before a new exporter scrape.
A previously successful up value passed the original check. The diagnostic
engine correctly refused missing input but missed an expected localization.

After [separate preregistration](RECOVERY.md), `c30aed9` required a successful
scrape timestamp newer than the readiness barrier. A different single 101 ms
canary saw the old sample 54.47 ms before restart and reached a fresh successful
scrape after 10.49 s. Four recordings agreed with 96 spans. Checkout was the
lead and signed replay passed. The earlier score is unchanged. No repeat of
the original sealed conditions or change to the P2 or diagnostic algorithms.

PR #15 had 11/11 first decisions, 3/3 eligible leads, 0/10 incorrect release
claims and 12 signed versions. It used HTTP-compatible peers. The new study
changes the case mix and measurement path. It reveals a startup condition
those peers omitted. Comparing the fractions does not measure improvement.

## RS1 sustained operation

Frozen separately at `6059b34` before the readiness fix. A 1,800.005 s run
scheduled four bursts of eight gateway requests every 30 seconds. The bounded
workload creates a new application chain per window. Prometheus and the exporter
persist except for one intentional database restart. Each AEGIS reader is a
fresh process. This measures cold-reader recovery, not a continuously running
worker or a server capacity ceiling.

| Measure | Observed |
|---|---:|
| Gateway orders, service spans | 1,920 and 5,760 |
| Average orders/s, application errors | 1.067 and 0 |
| Gateway driver p50 / p95 / p99 | 3.225 / 6.170 / 8.935 ms |
| Burst end to first observed retrieval p50 / p95 / p99 | 519.664 / 673.840 / 682.224 ms |
| Cold reader p50 / p95 / p99 | 132.263 / 199.340 / 611.290 ms |
| Bursts retrieved | 240/240 |
| Verified windows | 60/60 |
| Unique service recordings | 720/720 |
| Missing, extra, duplicate observations | 0 / 0 / 0 |
| Counter resets observed | 1 |
| Historical read restored | 0.410 s, identical pre-restart rows |
| First scheduled post-restart burst retrieval lag | 667.91 ms from burst end |

The client returned unavailable during shutdown. The 0.410 s historical
read does not measure scrape resumption. The restarted monitoring source
delivered the next scheduled burst. The targeted check above measured
fresh-scrape readiness independently. The run finished with no stop triggered.

| Resource scope | Measurement |
|---|---|
| Host | M3, 8 GiB physical RAM, minimum 24% on macOS memory pressure indicator |
| Sustained process tree | 884 samples, peak 127.03 MiB aggregate RSS, maximum four observed processes |
| Sampled CPU | 42.33 core-seconds over 1,805.24 s including startup, 2.34% of one core |
| First and last 50 samples | Median RSS 80.45 and 45.12 MiB |
| System swap | 5,838.12 MiB initial, 6,619.56 peak, 5,255.06 final |
| Free disk minimum | 79.76 GiB |
| Monitored scratch | 333 → 861,278 logical bytes. Sustained private archive 392,794 bytes including separate keys |
| RS2 lab | 122.95 MiB sampled peak |
| Separate Grafana browser journey | 1,257.36 MiB peak across up to 28 sampled processes including Chrome, Node, Grafana, Prometheus, Python and viewer |

Host pressure and swap include unrelated work. A transient swap excursion did
not persist for two consecutive samples. RSS can count shared pages twice.
Two-second sampling can miss spikes, short-lived readers and their CPU.
The trials partly overlapped in wall time. Their process trees were sampled
separately. No net increase in the first-to-last RSS medians was observed.
Restart, paging and short duration prevent a leak-freedom claim. No remote
workers, sustained Grafana workload or customer scale were tested.

## Demonstration and responder readiness

The standalone unscored walkthrough reached the recorded viewer in 13.19 s
from a fresh local virtual environment with cached dependencies and verified
vendor binaries. This excludes vendor download and human input. One launch
command, opening the URL, filling the viewer code, submitting it and selecting
1.1 give a first release decision in five actions after prerequisites. One
service link opens Grafana for a signed-in user. Previously the range link
required manually selecting the service. Authentication steps are additional.

The signed walkthrough compared 0.59 vs 93.76 ms checkout medians. The next
case showed a shared dependency failure and the third withheld attribution
with 80 of 96 spans. The CLI stopped cleanly. Rendered Chrome tests exercised
three decisions, 16 exact supported phrasings per decision and eight rejected
inputs per decision. All 48 supported answers matched their cited projections,
all 24 other requests were declined, with no question-triggered network traffic.
This verifies deterministic rendering and reference resolution. It does not
independently prove every claim. Light and dark checks each sampled 27 controls,
with no missing labels, missing linked elements or overflow. Keyboard focus,
320 px width, system mode and lock clearing were checked. The final service-row
placement was separately exercised by keyboard through real Grafana.

The [prior responder protocol](../responders/PROTOCOL.md) was reused. The first
automated rehearsal included the missed release. The three complete walkthrough
tasks then tested the intended contrast separately. Each software rehearsal
assigned 18 counterbalanced schedules, 54 tasks and 18 per condition. The
harness accounted for nine deliberately invalid responses, nine unsafe choices
and nine timeouts. Do not combine them into participant numbers. No humans
were enrolled, no workload ratings collected and no business benefit inferred.
Plan one exploratory block of 18 independent consenting respondents, one per
schedule. Budget about 15–20 minutes per person including consent, onboarding
and up to nine timed minutes. This balances ordering and is not powered for an
effectiveness claim. Use new concealed cases and independent adjudication.
[Instructions](../responders/PARTICIPANT.md) and [collection and analysis](../responders/README.md)
remain unchanged.

## Protected hosting

The pre-existing Vercel synthetic replay rendered. The normal browser session
advanced minute 9 to 10 (checkout 313 ms) and returned to 9. Health returned
ok. The project was READY on Hobby with Standard Protection. Seven of seven
uploaded source identities matched local SHA-1 digests. The active firewall
had a deny rule. An older READY production release was marked as a rollback
candidate. No rollback was executed.

Fresh private Safari reached Vercel login for the deployment page and replay
API. The production alias returned 403 for both page and health. A separate
cookie-free HTTP client saw 302 on the deployment page, replay and readiness.
Chrome Incognito previously displayed a response without a separately proven
signed-out state. The reason remains uncertain. No general claim of universal
denial is warranted. The authenticated readiness endpoint and paid add-on
inventory could not be independently verified. A team cost query returned
costs_not_found. No new share link, deployment, access or billing change.
The native demo stays local pending clearance of any recorded derivative.

## Conservative assessment

Under the [existing scoring rubric](../../../docs/strategy/README.md#product-maturity),
integration readiness moves from 5 to 6 (1+2+1+1 → 2+2+1+1).
A bounded operator can now move from an actual scrape and genuine deployment
status to a rendered investigation, a scoped dashboard and a replayable record.
The single point reflects completion of that workflow. The evidence tier,
user fit and rollout scores remain unchanged. No field validation or
production credential lifecycle. Retain all other PR #15 ratings including
overall engineering 8.9, production readiness 7.4 and portfolio value 9.5.

Priorities for separate approval are the missing authenticated hosting and
billing checks, independently administered read-only source identities and
revocation, then the consented responder block. No pilot or recovery change.
