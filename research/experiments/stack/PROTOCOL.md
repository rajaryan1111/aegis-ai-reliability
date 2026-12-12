# Real-stack qualification · approval and preregistration

The owner approved this bounded milestone on 12 December 2026 from PR #15 at
`72db97249b653cae5a9fb28108a404c1d8e9347f`. Preserve all accepted P0–P7 and
release checkpoints. This approval permits verified project-local vendor binaries,
controlled local deployments with genuine GitHub history, read-only diagnosis,
review of protected hosting and release-compatible demonstration material. No paid
service, open hosting, privileged recovery, customer pilot or model change.

## Limits and stops

Use native Darwin arm64 Prometheus and Grafana OSS after checking vendor SHA-256.
Keep installs below 3 GiB, live scratch below 1 GiB, aggregate application RSS
below 2 GiB and free disk above 10 GiB. Use loopback, one serial client, no public
workload, fixed recording names, sample and query caps, one Go scheduler per
service and bounded memory targets. Stop for a budget violation, two consecutive
pressure samples below 10% available, persistent swap growth over 768 MiB from
start or a 35-minute sustained run. Sample resource use including children.
Record failures and preserve signed evidence in owner-only storage outside Git.
Remove temporary servers and downloaded tooling after verification.

## RS1 · operational qualification

One sustained run, 60 scheduled half-minute windows, target 1,800 seconds.
Exercise 32 real gateway calls per window in four bursts. Use the existing local
HTTP application and SDK, a bounded exporter and official Prometheus. Check
counts against spans and range retrieval, idempotence of repeated scrapes, counter
reset, cold AEGIS reader restart and Prometheus restart with the same data.
Report missed windows, duplicate identities, errors, recovery time, latency
nearest ranks (50/95/99), throughput, ingestion lag to first retrieval, process
and host samples, storage and integrity. Require clean shutdown, valid receipts
after restart and no silent loss or duplicates. Inspect trends without asserting
leak freedom. No Grafana browser or remote GitHub load in the sustained loop.

## RS2 · blinded diagnostic inputs

Freeze the controller before one new capture. Use 16 v1 baseline requests and
16 alternating matched requests (8 per checkout revision) per case. Use actual
OTel spans and official scrapes of comparison gauges derived from those spans.
These share instrumentation. Compare to existing P2 rank on the same cuts and
the published PR #15 counts descriptively. Use a local rollout journal tied to the
actual switch, separately labeled from remote GitHub. Qualify GitHub status and
correlation separately so API latency does not define the local switch time.
Do not pass case names, fault controls or answer keys to the diagnostic engine.
Ordinal identifiers only. No tuning against outcomes or rescoring new captures.

| First cutoff | Required outcome |
|---|---|
| healthy, two short spikes, elevated but stable latency distribution | healthy |
| isolated v2 checkout lookup delay | release, checkout |
| inventory outage at rollout, cascading inventory delay and errors, gradually increasing inventory delay | dependency, inventory |
| missing inventory, delayed inventory, incomplete change record, monitoring outage, shared problems plus v2 delay | abstain |

Reopen only the delayed case after delivery and require checkout. Count first-cut
detection on measured threshold crossings versus nine designed incidents and three
controls, correct localization on four eligible cases, all five required holds,
unsupported leads and incorrect release attribution on eleven negatives. Measure
span and provider coverage, end-to-decision delay from rollout and computation
time, and independently reconstruct every signed version. Require no unsupported
release lead, no unsafe automated action and full signature verification. Report
any failed predictions explicitly. No promotion of diagnostic defaults.

## RS3–4 · external and user workflows

Check a real PromQL instant and bounded range, labels, freshness, staleness,
missing data, errors and cardinality. Verify authenticated Grafana dashboard
navigation and denial, service and UTC interval. Validate GitHub deployment and
status against a genuine controlled revision, preserving raw IDs privately.
Test ambiguous, unsafe, misleading and cited questions. Verify responder packet
compatibility with the [existing protocol](../responders/PROTOCOL.md) only.
No human inference without independent consent. Inspect supported Vercel access,
protection, health, synthetic replay, source and rollback. Require confirmed
access boundaries and release review before any hosted change. Preserve negative
findings. Run the repository checks, PR and main CI. External gates stay separate.
