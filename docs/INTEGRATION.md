# Investigate a release with existing monitoring

AEGIS helps an engineer choose a defensible first check when a service slows near a rollout. It compares measured symptoms with changes, shows conflicting evidence and withholds a lead when information is insufficient. An investigation cannot alter infrastructure.

[Measured lab results](../research/experiments/integration/RESULTS.md) · [Blinded comparison](../research/experiments/responders/README.md) · [Source governance](INTEGRATION_GUIDE.md) · [Original controlled lab](CONTROLLED_RELEASE.md)

For the [native Prometheus and Grafana lab](STACK.md), use the dedicated launch command. The quick demo below uses compatibility peers. Service-specific Grafana links pass the configured raw source label as `var-service` and epoch-millisecond bounds in UTC. Configure that variable before relying on a service link. A 429 or explicit Retry-After response ends the attempt without automatic retry.

## Start in two commands

Use Python 3.12, uv, a browser and an ordinary local account. Keep at least 10 GiB free. Run from the repository root on trusted storage. Keep `~/AEGIS-private` outside sync services. The locked installation uses no model, container, database or external monitoring server.

```sh
uv sync --locked --no-dev --group live
uv run --no-sync python -m aegis.live demo
```

Open the exact numeric loopback address printed by the terminal. Read the temporary code from the owner-only file named on the next line in a private editor. Enter it in **Local access code**. Avoid displaying the terminal, code or private evidence in recordings. The viewer expires after 15 minutes.

The demo starts after ten seconds. It serves real checkout traffic on this machine. The monitoring and deployment APIs in this mode are local compatibility peers. The Prometheus responses come from measured spans and are not independent corroboration. The GitHub records and errors are deliberate scenarios, including a fixture SHA identifying the accepted code base. No deployment is created. Neither the demo nor replay reads your configured sources.

**Live collection** follows the latest finished decision every two seconds. A short case can finish between polls. **Recorded replay** indicates collection has ended. Select a saved decision to pin its original cutoff. **Refresh** reloads the saved results, without performing network pulls. **Lock** clears the view. Ctrl-C stops the viewer. Only the CLI can start another collection.

## Three-minute walkthrough

| Time | Action and interpretation |
|---|---|
| 0:00–0:35 | Show the environment label and expand Data sources. Explain that request timings and status codes are measured, and the provider APIs here are controlled. |
| 0:35–1:10 | Select case 1. Compare checkout v1 and v2 with linked inventory medians. Ask “Why did checkout latency increase?” Select an evidence reference. The v2-specific wait makes checkout a useful first check. |
| 1:10–1:45 | Search for “dependency candidate”. In case 2 both versions fail, and inventory is affected on the same request paths. Ask about counterevidence. A coincident release does not explain the shared pattern. |
| 1:45–2:20 | Compare decisions 6.1 and 6.2. The first lacks 16 inventory spans. Show event and arrival times, then reopen the first version to confirm it remains unresolved. |
| 2:20–3:00 | Case 8 has a mismatched revision. Case 10 has an unavailable monitoring source. Explain why a defensible next step can be to repair the evidence gap. Demonstrate a local handoff export only on an authorized machine. |

**Résumé wording** — Built a read-only reliability investigation workspace that correlated OpenTelemetry traces, Prometheus recording windows and deployment metadata. Tested delayed evidence, misleading changes and safe abstention with owned HTTP workloads. Prepared a blinded responder evaluation. No production customer, human performance or business savings claim.

## Connect an authorized source

1. Confirm the project, services, read permissions, data purpose and retention with the owner. Use one approved source scope per file. This local profile is for one trusted operator. Never use arbitrary third-party endpoints.
2. Run `uv run --no-sync python -m aegis.live setup`. This creates `~/AEGIS-private/integration/sources.json` without overwriting an earlier file. Edit it locally. Start with the generated Prometheus-only configuration. The optional GitHub and Grafana fields below illustrate one project. Replace example hosts and identifiers with authorized values. Remove optional blocks that do not apply.
3. When needed, set `prometheus_token_file` or `github_token_file` to the absolute path of a separate owner-only regular file containing a single read token. Use the narrowest read grant, including only deployment read access for the selected GitHub repository. Do not put token values in JSON, command arguments, URLs, tracked files or the browser. Use mode 0600 and a private parent directory. For remote access use trusted HTTPS with certificate validation. Numeric loopback HTTP is for owned, isolated local testing only.

```json
{
  "prometheus": "https://metrics.example.org",
  "services": {
    "shop-edge": "gateway",
    "billing": "checkout",
    "stock": "inventory"
  },
  "step_s": 5,
  "fresh_s": 30,
  "github": "https://api.github.com",
  "repository": "example/shop",
  "environment": "staging",
  "service": "checkout",
  "grafana": "https://monitor.example.org/d/checkout/service-health"
}
```

4. Test, then collect. A successful check validates source responses for the selected interval, not service health. Missing or invalid configured sources produce a nonzero check exit. A failed connection can still be investigated with collect. The resulting workspace displays the gap and withholds diagnosis.

```sh
uv run --no-sync python -m aegis.live check --seconds 60
uv run --no-sync python -m aegis.live collect --seconds 60
```

For a different authorized file, add `--config /absolute/private/path.json` to setup, check or collect. For an earlier measurement interval use `--end UNIX_SECOND` with check or collect. This is a new read of older measurements. The source arrival is the time of this pull. It cannot establish which data an operator had at that earlier time.

5. To include earlier verified decisions use `collect --previous RUN_UUID` with the same configuration. Each invocation creates a separate signed record. Search by service, revision, commit, severity, outcome or time. Similarity only compares earlier affected service sets. It does not learn from or reuse previous hypotheses. For at most 16 decisions in one linked history, retain all parent records. Start a fresh history on a change in access or ownership. Never repurpose a credential file or reuse a previous UUID for a different principal.

```sh
uv run --no-sync python -m aegis.live verify RUN_UUID
uv run --no-sync python -m aegis.live view RUN_UUID
```

Verification rebuilds the decision from authenticated input and compares hashes. Viewing a recorded run does not recontact monitoring. One local account controls data, settings and keys. The scope fingerprint covers the configured origins, mappings, token paths and range policy. It cannot detect a change of account behind unchanged endpoints or token paths. Do not share this profile across tenants.

## What the adapters accept

**Prometheus.** The [range API](https://prometheus.io/docs/prometheus/latest/querying/api/) receives one generated selector restricted to the configured services and four gauges. The interval is inclusive, 1–600 seconds, at most 121 evaluation timestamps, step 1–60 seconds and fresh limit 1–600 seconds relative to the selected end. Up to 48 series and 360 deduplicated recording rows are accepted. Responses are capped at 256 KiB. Narrow the interval when the signed input would exceed 128 KiB.

| Required recording | Unit and meaning |
|---|---|
| `aegis_requests` | Integer number of requests in this window |
| `aegis_errors` | Integer number of failed requests in the same window |
| `aegis_latency_seconds` | Median duration in seconds, converted to ms |
| `aegis_observed_seconds` | UTC Unix second of the actual observation, not the repeated evaluation |

Each service/revision pair needs matching `service` and `revision` labels and the same additional labels on all four series. Pre-aggregate multiple instances into one series per service and revision per gauge. Configure non-overlapping windows and aligned evaluation steps. For example, a recent checkout recording of 24 requests, two errors and 0.083 seconds median maps to 24 requests, two errors and 83 ms. Supply an actual observation timestamp with it. Cumulative counters, arbitrary dashboards and raw histograms require upstream recording rules. Do not rename counters to force a match. Repeated unchanged observations are counted once. Conflicting samples are rejected. Missing and stale do not mean healthy.

The configured comparison splits the selected range in half, compares medians of per-window medians and calculates error fractions from totals. A 25 ms rise or 25 percentage point error rise flags a symptom. These medians differ from a request-weighted percentile. Compare like-sized windows. The configured path cannot invent a trace tree or promote a revision to causal lead from aggregates alone.

**GitHub.** Use the [deployment list](https://docs.github.com/en/rest/deployments/deployments) and [status history](https://docs.github.com/en/rest/deployments/statuses) with GET only. Configure one repository, environment and target service. The adapter reads at most 100 deployments and checks at most five created from ten minutes before the window through its end, with up to ten statuses each. Truncated responses fail closed. Only in-range status outcomes count. A rollout created earlier than this lead-in can be missed. The latest status at the selected end is used. Conflicting duplicate IDs, wrong environments, malformed SHAs, unsupported labels and incomplete metadata cannot support a release conclusion. Use simple immutable revision labels. A matching ref is a hint, never proof that a particular commit received traffic. No webhook or write credential is used.

**Grafana.** Supply a trusted `/d/UID/dashboard` URL without query parameters. The optional link adds the exact [from/to range](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/create-dashboard-url-variables/) in UTC epoch milliseconds. Your Grafana session enforces its own access. No API token, labels, payload, case, grant or private URL query is added. Opening a link contacts that destination.

## Architecture and safeguards

```mermaid
flowchart LR
    P[Authorized Prometheus] -->|Bounded range| A[Owner CLI]
    G[GitHub deployments] -->|Read-only status| A
    L[Owned gateway → checkout → inventory] -->|OTel and local API peers| A
    A --> B[Validated observations and arrival clocks]
    B --> C[Signed owner-scoped input and optional trace cut]
    C --> D[Compare measurements or withhold attribution]
    D --> V[Authenticated local viewer]
    V -->|User opens UTC link| F[Grafana]
    C --> H[Verified earlier symptom sets]
    H --> V
    V --> Q[Local cited questions and text export]
```

The network adapters return a status, fixed message, arrival, scoped digest and normalized rows. Keep future sources behind this contract. Only an actual parent span and a matching trace, interval and timing can produce an observed edge. A five-second age marks it stale. Absent traces are displayed as unavailable. No inferred edges are currently supplied. The original OpenTelemetry engine still operates on complete matched spans. The integration lab additionally requires metric parity and coherent release context. Configured aggregate pulls do not ingest external spans.

The browser recognizes seven question families and explicit aliases using whole-question matching. Select a preset for the supported wording. Answers and references are built from the selected decision. Unknown requests and instructions appended to questions are declined. There is no model prompt, command interpreter, tool execution or network retrieval for questions. A terminology change requires a tested template. A separate human grant and independent recovery path from earlier work have no interface here.

## Failure handling, cleanup and hosting

- **Invalid file or access denied.** Check file ownership, mode, exact host, repository, environment and read scope. The intake refuses redirects, embedded credentials and arbitrary query paths. Correct the private file and rerun check. Do not publish configuration for troubleshooting.
- **Missing or stale.** Verify all four recordings, unit conversions, matching labels, steps and observation timestamps. Try a different approved interval. An absent GitHub source leaves release context missing. Use an explicit deployment status rather than inferring success from a tag.
- **Unavailable.** Check the source locally. The client uses 1.5 s socket timeouts, at most two attempts per request, and per-source elapsed budgets of four and eight seconds. DNS and host scheduling can affect wall time. Browser refresh cannot reconnect a failed source. Use a fresh CLI pull.
- **Stopped viewer or expired grant.** Issue a new view command with the same UUID. The server binds only to loopback. Ctrl-C closes it and removes its code file. A forced kill can leave an inert file. An expired, altered or incomplete receipt must stay unavailable.
- **Retention.** Under `~/AEGIS-private/integration`, each run has one UUID directory and a corresponding `keys/UUID` file. Read access expires after 30 days. Deletion is manual. Stop the viewer, check history dependencies, then remove only the verified disposable run, matching key and any local text exports. Preserve scored records and failures within the approved policy. Never delete the parent directory. Local signatures detect corruption but do not defeat a privileged account with the key.
- **Hosting.** The [protected replay](PROTECTED_REPLAY.md) includes synthetic examples and fixed published comparison tables. Keep new source pulls, private records and the local viewer out of that bundle. See the [independent reader kit](READER_QUALIFICATION.md). Future shared hosting needs revocable identity and tenant isolation, outbound policy and secret management, an always-available worker, durable scoped evidence storage, an audit custodian, lifecycle deletion, tested independent backups and explicit operational funding. No replacement or promotion is approved here.

## Rotate or withdraw read access

Register only an operator-approved source. For remote HTTPS, the reader checks
every DNS answer before opening a socket. Local, non-global, reserved, mixed
and transition addresses are denied. The connection uses a checked numeric
peer and verifies the original hostname with system TLS trust. Only the exact
numeric 127.0.0.1 origin is reserved for the local lab, including verified TLS.
Do not configure a private service as a public endpoint. The current reader
cannot authorize private-network remote sources. Keep an independent egress
policy. System resolver delays are outside the Python socket timeout.

1. Issue a replacement short-lived read grant at the provider. Use a private
   directory, write the new single token into a separate 0600 file and atomically
   replace the token at the registered path. Run the existing **check** command.
   A request already in flight may use the previous grant.
2. Withdraw the old grant at the provider. Verify denial through an authorized
   operator check. A file rotation alone cannot revoke a remote grant.
3. On denial, check permissions, expiration, certificate trust and the registered
   origin. A certificate rejection ends the pull immediately. Never turn off
   TLS verification. Rate limiting stops the pull. Try later.
4. If the origin changes, validate it and start a new history. Never combine
   an earlier source receipt with a different scope. Already signed local
   evidence remains available until the owner removes it or access expires.
