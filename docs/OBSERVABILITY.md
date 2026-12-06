# Operational evidence

Propagate a request/trace ID across ingestion, normalization, rank, retrieval, graph steps, policy, decision, dispatch, observation and reporting. Use OpenTelemetry spans with stage, duration, outcome, version, bounded system class and retry status. Keep high-cardinality incident identifiers in restricted traces. Never emit credentials, raw prompts, personal labels, grant material or raw tool payloads.

| Signal | Rule for the demonstration | Response |
|---|---|---|
| Ingest delay, quarantine and telemetry loss | Missing expected channel or observation more than two expected intervals late | Mark stale and hold verification |
| Queue age, lease churn, run deadline and job failures | Oldest job exceeds its deadline or two consecutive lease losses | Stop retries at the recorded bound, direct operator to the job ID |
| Model latency, token reservation/actual, abstention and unsupported rate | Any attempt to exceed provisioned limit or empty result during diagnosis | Terminate inference and show fallback |
| Policy denials, duplicate dispatch, stale generation, audit gaps | An unauthorized effect or missing transition | Disable writes, isolate and reconcile against target receipts |
| Baseline/pre/post request count, errors, p95 and stale probes | Any recovery condition missing | Report inconclusive or unhealthy under the [observer contract](APP_FLOW.md) |
| Process peak RSS, VM use, free disk and API latency | Approach resource ceiling or disk reserve | Pause optional profiles and retain run metadata |

Retain a local structured summary and optional Collector export. Track exporter queue overflow and lost spans explicitly. Audit persistence is transactional and independent of operational telemetry delivery. Use the same synthetic canaries and retention checks for logs, traces and exported reports. [Governance](DATA_POLICY.md)
