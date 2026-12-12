# Protected incident replay

This viewer is a separate productization milestone based on the accepted P7 merge `88dea52`. Vercel Authentication gates the HTML and API. Only project-authorized viewers should have access. Use the protected deployment URL from the project dashboard. Do not publish access links, attach public domains, or deploy the repository root.

## Investigate a recorded rollout

**Two minutes.** Sign in with project access. Select **Investigate a recorded
rollout**. In A, checkout v2 took about 85 ms longer in both sessions. Follow
E2 to the medians, then E3 to see why inventory is a weaker explanation.
Ask **Did v2 cause this?**. Read the limits and the next safe check. Switch
to B. Both versions fail alongside inventory. Compare C, where missing
observations make attribution unsafe, and D, the healthy control. Export
the investigation and return to the synthetic replay.

**Technical walkthrough.** Compare both sessions, search for inventory and
follow the reference links. The same-origin GET selector on
`/api/replay?record=A` accepts only A through D, separate from synthetic
parameters. Python computes paired differences and compares observations
from the [published first decisions](../research/experiments/controlled/RESULTS.md).
The fixed path comes from the [controlled application](CONTROLLED_RELEASE.md).
Choose one of five cited questions or type its displayed wording. The
browser matches locally against the answers in the recorded response.
Unrecognized text receives no factual answer. Try **What recovery should
a human review?** and inspect the reference. No proposal or grant is issued.
Switching records clears the answer. The exported draft leaves unverified
impact and root cause open. The hosted service has no live
connection, raw spans, arbitrary history or signed archive. Reopen a local
session for trace detail, comparison across decisions and signed verification.
The [five-graph experiment](../research/experiments/replication/RESULTS.md)
is separate and never runs on this host.

```mermaid
flowchart LR
  A[Owned HTTP traffic] --> B[Local OpenTelemetry and monitoring]
  B --> C[Scoped signed decisions]
  C --> D[Local investigator]
  E[Published controlled aggregates] --> F[Protected Python comparison]
  G[Synthetic samples] --> H[Protected P2 replay]
  F --> I[Authenticated browser]
  H --> I
```

## Try the replay

Choose **Checkout latency**. Compare minutes 6 and 7, then advance to minute 11. The current breach clears while the crossing remains in Detection evidence. Select **Cart latency** and minute 7 to compare the rank with the individual samples. **Steady traffic** with **Breaching only** shows the empty state. The slider accepts arrow keys, Home and End. The URL preserves the scenario and minute. Expand the sample table for exact chart values.

## Boundary and API

The browser requests same-origin `GET /api/replay?case=checkout&step=9`. The fixed cases are checkout, cart and steady, with integer steps 1–12. A separate `GET /api/replay?health=1` checks the function only. No tenant selector, file, URL, model endpoint or write operation is accepted. Repeated, malformed and unknown selections return 400. Cross-site browser requests return 403, non-GET requests 405, instance bursts 429 and handled computation errors 503. Responses exclude CORS grants and use no-store. The UI discards stale responses and hides old results on failure.

The function builds an in-memory prefix of newly authored synthetic samples for four services. It calls P2 causal windows, detection and ranking. This demonstration uses a 200 ms threshold and fixed references with scales of 15 ms, 1 percentage point and 10 requests. These settings are independent of the native lab. Each service series contains [latency in ms, error count, request count] per minute. Alerts identify the first minute of each contiguous crossing. Rankings report the strongest standardized deviation and its channel. They provide no causal probability. There is no inference, durable state, database migration, approval authority, audit journal, rollback execution or access to private study files. Use the [local viewer](../research/experiments/p5/README.md) for governed workflows.

## Build, verify and restore

Run `python -m pytest -q tests/test_preview.py` in the locked development environment. Run `node --check research/experiments/p5/ui/replay.js`. Build the local React filter separately using the [UI instructions](../research/experiments/p5/ui/README.md). It is excluded from the hosted bundle.

Use a clean staging directory. Copy exactly these seven files from the reviewed revision, retaining the listed destinations.

| Source | Destination |
|---|---|
| research/experiments/p5/ui/index.html, console.css, replay.js, vercel.json | Project root with the same filenames |
| research/experiments/p5/ui/api/replay.py | api/replay.py |
| aegis/__init__.py, aegis/detection.py | aegis/ with the same filenames |

Confirm Hobby, existing project protection and no paid add-ons before upload. No install step, third-party Python packages, secrets or environment variables are required. Deploy a preview first. Compare source digests against the upload, test denial in a signed-out browser, then verify health and the steps above with authorized access. The function timeout is 10 seconds. Cold starts and free-tier limits apply. The 180 requests per minute ceiling is per warm instance. It provides no distributed quota. Keep the prior protected deployment. Promote only the tested build, then verify the protected URL again. For rollback, restore the last known good deployment in Vercel, confirm protection, and repeat the same checks. Rollback needs no migration. External distribution, hosted tenant operations and scientific evaluation retain their own gates.

## Required domain guard

On Hobby, Standard Protection leaves the production domain public. The first anonymous probe of that domain returned synthetic data. The deployment URL itself required login. The project now has an active firewall deny rule for the production hostname. Preserve the rule through promotion and rollback. Never distribute the production alias. Use the authenticated deployment-specific URL. Before and after any promotion, check the alias from a clean session for HTTP 403 on both the root and API. Check that the deployment URL requires login and that an authorized session can render a scenario. Repeat the review before adding any domain. No private records, credentials or mutation routes are included in either build.

## Engineering quality milestone

```mermaid
flowchart TD
    Visitor[Browser] --> Gate{Vercel authentication}
    Gate -->|Denied| Login[Sign in]
    Gate -->|Authorized| UI[Replay controls]
    UI -->|Same-origin GET| API[Python function]
    API --> Dataset[Synthetic prefix]
    Dataset --> Detector[Causal windows and ranking]
    Detector --> UI
    Alias[Production domain] --> Block[Firewall denial]
```

The protected URL restores case, step, service, filter and section. Back and Forward navigate selections. System follows the OS palette. Explicit light or dark preferences use local browser storage when available. Use the slider keys to inspect a minute, the chart to inspect a plotted observation, or the expandable table for exact samples.

Use `?health=1` for function liveness and `?ready=1` to exercise the checkout detector, ranking and known crossing. A failed canary returns 503. Check Vercel function logs for the fixed replay_unavailable event. Logs omit queries, headers and exception text. A throttled client should honor Retry-After. No distributed limiter or continuous alerting is deployed. Site metadata after authentication can describe the initiating site. Permit top-level document navigation only for the two exact status queries when cross-site. Cross-site replay reads stay denied. The authentication edge is mandatory. Fetch Metadata alone cannot authenticate anyone.

For this Vercel project a preview must be rebuilt for the production target using the verified preview deployment ID. Compare the seven source digests between builds, preserve the deny rule and keep the last known good production build for rollback. Verify private access again after the build. [Reproducible browser tests](../research/experiments/quality/README.md#browser-regression)

## Advanced hardening · operator checks

Every function response includes a server-generated X-Request-ID and Server-Timing app duration in milliseconds. Match the UUID against the single JSON event in function logs. The application emits only event, route, status, request_id and duration_ms. Platform request logs have their own retention and fields. Never include secrets in URLs. No request body, cookie, client ID or exception text belongs in application logs.

For a fixed window and route, count 503s over 200s plus 503s, record 429s separately, and take p95 duration over successful calls. Do not treat a missing sample as uptime. The measurement excludes network transit and startup. There is no external monitor. Probe health first, then ready. A 429 calls for a one-minute pause. Each warm instance admits at most eight simultaneous computations. A busy response returns 503 and Retry-After of one second. Check for replay_busy versus replay_unavailable before a single manual retry. Health skips the computation limit but still uses the request quota. Repeated canary failures require rollback to the last verified protected deployment and rechecking the domain guard. A log sink failure can leave a gap in telemetry.

Run `python -m research.experiments.hardening.load` in a fresh locked Python 3.12 environment. Four threads issue 144 in-process WSGI requests across all scenarios and minutes, then 40 quota probes. No real traffic is generated. Run `semgrep scan --metrics=off --config research/experiments/hardening/replay-checks.yaml --error research/experiments/p5/ui/api/replay.py research/experiments/p5/ui/replay.js aegis/__init__.py aegis/detection.py` for the scoped static checks. After the [browser harness](../research/experiments/quality/browser.mjs) completes with profileOnly true, call `assertAudit(await audit(page))` from [access.mjs](../research/experiments/hardening/access.mjs). This samples controls, focus, references, sizes, border contrast and overflow. Screen-reader user testing remains separate.

## Resilience checks

Only the 36 fixed synthetic responses can enter the process cache. Request validation and rate admission precede lookups. Request IDs, response headers, quota responses and exceptions are never reused. Readiness always recomputes its canary. A deployment starts with an empty cache. No invalidation is needed for these revision-local constants.

From the root use Python 3.12 in the locked environment.

- Run `python -m research.experiments.resilience.bench burst` for 144 mixed requests per fresh process. Mode `memory` changes only the log sink. Mode `soak` runs four concurrent requests every two seconds for three minutes. Output lists requests/s, p50, p95, p99 in ms, peak bytes and late peak growth. Each call must have one unique trace. Do not run load tests on Vercel.
- Pipe a single bounded window of application JSON lines into `python -m research.experiments.resilience.monitor`. A nonzero exit flags missing or malformed data, saturation, unavailability, throttling or successful p95 above 250 ms. Check readiness for unavailable events, stop retries on throttling, and review durations for latency. This is a local alarm check without persistent collection or external paging.
- Run `python -m research.experiments.resilience.rollback` from an accepted Git checkout with PR 11 history. It stages only the seven release files, validates five probes, corrupts a disposable candidate and switches back to the verified previous code. Provider aliases remain untouched. A real rollback still needs the protected Vercel workflow above.
- In an isolated CI checkout, run `npm ci --ignore-scripts --no-fund` inside research/experiments/resilience/browser and then `python3 -m research.experiments.resilience.browser_lab` from the root. Use Chrome and Node ≥22.19. The audit targets loopback, uses the actual Python replay handler and requires an observed successful API request. No authentication material or private database is used.
