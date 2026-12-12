# Investigate a checkout release on this Mac

A rollout begins and checkout slows. Is the new revision the best place to start? The local lab serves real HTTP requests through gateway, checkout and inventory. It measures the effects of deliberately introduced test conditions. AEGIS only recommends a diagnostic check. Nothing in this viewer can change a service.

[Results and limitations](../research/experiments/controlled/RESULTS.md) · [Protocol](../research/experiments/controlled/README.md) · [Protected synthetic replay](PROTECTED_REPLAY.md)

## Start a private demonstration

Use a non-root account, a clean checkout, Python 3.12, uv and a browser. Leave at least 10 GiB free. Keep `~/AEGIS-private` on trusted local storage, outside shared folders and cloud sync. Run from the repository root. The first sync may fetch pinned dependencies. No external service credentials, database setup or model download are required.

```sh
uv sync --locked --no-dev --group live
uv run --no-sync python -m research.experiments.controlled demo
```

1. Open the exact numeric loopback URL printed in your terminal. Open the temporary code file named on the next line in a local editor. Enter its contents in **Local access code**. Keep the file, terminal and clipboard out of recordings. The code is never printed and expires after 15 minutes. Use a private browser window.
2. Collection starts after 15 seconds. **Live collection** follows the latest completed decision every two seconds. A short case can complete between polls. Choose a case to pin its cutoff, or use the arrows. The list retains every decision. **Recorded replay** means collection has stopped. If you join late, the decisions remain available.
3. Start with the summary and next check. Select an evidence reference to inspect the exact input digest. Compare checkout and linked inventory medians. Expand a candidate to read evidence against it. Times are UTC and freshness is measured at that decision. **Export text** writes a private handoff to the browser's download location. **Lock** clears the view.
4. Stop with Ctrl-C. The workload closes listeners after each case and the viewer retires its temporary code on normal exit. A forced process kill can leave an inert code file. No long-running agent, remote database, background upload or recovery job remains.

Keep the printed run UUID private. In the commands below replace `RUN_UUID` with that ID. Verification reconstructs each signed decision from disk without starting the services. Viewing it starts a fresh, time-limited local viewer.

```sh
uv run --no-sync python -m research.experiments.controlled verify RUN_UUID
uv run --no-sync python -m research.experiments.controlled view RUN_UUID
```

To run the full 12-condition comparison once, use `uv run --no-sync python -m research.experiments.controlled benchmark`. A new run gets its own private directory and randomized condition order. The evidence in the results page is from two distinct sessions. Do not replace those trials or tune on their labels. To return to development dependencies, run `uv sync --locked`.

## Three-minute walkthrough for an authorized audience

| Time | Show | Explain |
|---|---|---|
| 0:00–0:35 | Local environment and collection indicator | A developer wants to avoid losing time investigating an innocent change. The calls, response codes, traces and timings are real. Traffic and faults are controlled. |
| 0:35–1:15 | Case 1, checkout v1 and v2 | The same two baskets reach both revisions. The new version performs a blocking discount lookup. Compare inventory on the same traces. A stable dependency strengthens the case for inspecting checkout. Open the cited measurements. |
| 1:15–1:55 | Case 2, inventory and both checkout cohorts | A deployment is still visible, but both versions fail. A shared inventory failure propagates upstream. Inspect its errors before blaming the release. |
| 1:55–2:35 | Case 3 decisions 1 and 2 | Initially the evidence is incomplete. Sixteen inventory spans arrive late. Reopen the original decision to show why the first investigator could not safely conclude more. |
| 2:35–3:00 | Case 4 and the offline verification command | Healthy traffic produces no incident. Reconstruct the record. The value proposition is a better first check, with no measured customer savings or responder time claim. |

Use a fresh owned session for a supervised demo. Do not forward exports, access links, screenshots, private benchmark records or keys. The hosted experience is synthetic only.

## Data flow and trust boundaries

```mermaid
flowchart LR
    T[Private workload controller] -->|Matched baskets| G[Gateway]
    G -->|HTTP + traceparent| C[Checkout v1 or v2]
    C -->|HTTP + traceparent| I[Inventory]
    G --> O[Local OTel SDK]
    C --> O
    I --> O
    T -->|Rollout record only| L[Arrival ledger]
    O -->|Allowlisted spans and metric reconciliation| L
    L --> P[Immutable signed cut]
    P --> R[Read-only comparison]
    R --> V[Authenticated local viewer]
    R --> H[Decision digest]
    T -->|Separate truth| S[Post-decision scorer]
    H --> S
```

- **Collection.** One Python process keeps three real ephemeral loopback HTTP servers on separate threads. Gateway requests carry a small order. Checkout queries inventory and prices it. v2 adds a discount calculation with an injectable blocking lookup. Propagated 503s are measured responses. Only the private driver changes waits and failure switches. No network parameter controls a fault. Sequential requests and timeouts cap pressure. This setup shares one host clock and failure domain.
- **Signals.** Explicit SDK providers retain all spans inside a capped run. The histogram measures monotonic handler seconds with bounded service, version, route, status and method dimensions. Its response counts reconcile with spans by version and status. Diagnostic duration uses server span end minus start in ns, including instrumentation overhead. Ingress keeps only allowlisted identifiers, timings, errors, revision and trace links. No raw bodies or credentials. See [schema](SCHEMA.md) and [projection contract](API_CONTRACTS.md).
- **Storage.** One writer seals a cut after the matched requests. The P1 publication primitive fsyncs and links immutable owner-scoped files. The local adapter stores small signed snapshots instead of modifying registered Parquet imports or provisioning another PostgreSQL role. One cut per version bounds memory and avoids the 60-second stride assumptions of offline replay. The evaluator alone joins the controller plan after diagnostic output. These are software boundaries within one trusted operating-system account. An administrator with the signing key can forge records. The hashes are not independent notarization.
- **Decision.** Use observed pre-rollout medians, error rates, nested-call timing and contrast between matched revisions. A change of 25 ms in a service median or 25 percentage points in errors flags it. The first qualifying request in a flagged window supplies descriptive onset. High severity requires a flagged service with at least one-quarter errors. A latency-only flag is Moderate. Missing spans, broken chains, uncertain rollout timing, stale evidence and unresolved contrasts withhold a lead. A common downstream change can explain simultaneous upstream symptoms. No calibrated probability or rollback command is produced. P2 is retained as a chart comparator. No shift-aware experiment or model is promoted.
- **Extensions.** A future authenticated connector would map its own stable source, clock quality and units into a scoped evidence adapter. Aggregated metrics must preserve missing trace information. Never synthesize trace edges for a range query. Approved future deployment would separate intake, tenant-scoped PostgreSQL metadata, immutable storage, policy, revocable viewer identity and independent backup before any external team uses it. No such integration or shared service is enabled.

## Safety, limits and troubleshooting

| Symptom | Safe response |
|---|---|
| Missing SDK or stale virtual environment | Run the locked sync above in this checkout. The deployed viewer has no live dependencies. |
| Bind, host or access denied | Use the exact loopback address. Do not use a tunnel, wildcard bind, proxy or public port. Stop the old viewer and reopen the recorded run for a new grant. |
| Memory, time or disk stop | Preserve the failed run. Check available disk and other workloads. The cap is 512 MiB process RSS, 32 MiB evidence, 180 seconds and 10 GiB free disk reserve. macOS free-memory checks run at case boundaries. Preconditions and runtime checks are local safeguards, not OS quotas. |
| Missing evidence, failed signature or interrupted session | Check exporter status and the signed receipt. Never substitute a later cut or modify the key. Only complete, unexpired runs are viewable. In-flight work can be lost before a cut is sealed. Keep incomplete captures for review. |
| No data in hosted replay | The hosted application has no connection to this lab. Use the [protected replay runbook](PROTECTED_REPLAY.md) for its own synthetic cases. |

Archive folders and keys are owner-only beneath `~/AEGIS-private/controlled-release`. A signed receipt expires after 30 days. Expiry prevents replay and does not erase files. Before expiry, follow the owner's archive policy for needed evidence. For a disposable run, stop the viewer, verify the exact UUID, then remove only that UUID directory, its matching `keys/<UUID>` file and any private downloads. Never delete the shared parent or unrelated cases. Preserve both scored sessions and failures under the approved retention policy. A separate-device backup and automated lifecycle service require later authorization.

The seven-file Vercel replay remains separate. This local environment requires persistent private state, direct process control and loopback listeners. Do not upload it or its archive. A curated recording could be packaged separately after explicit content review and release authorization. The existing protected synthetic replay and [rollback procedure](PROTECTED_REPLAY.md) remain the distribution boundary.
