# Investigate a rollout using Prometheus and Grafana

A checkout release and a slow dependency can produce the same customer symptom.
AEGIS compares requests on both checkout revisions, follows their inventory calls
and recommends a check. It withholds attribution when the observations conflict.

[Qualification evidence](../research/experiments/stack/RESULTS.md) ·
[Connect an authorized source](INTEGRATION.md) · [Protected replay](PROTECTED_REPLAY.md)

## Choose the right demonstration

| Route | What you see | Access |
|---|---|---|
| Quick local lab | Real local HTTP requests, simulated provider APIs and deliberate faults | Python 3.12 and uv |
| Native lab below | Fresh local orders, OTel and an official Prometheus scrape. The viewer opens a recorded decision with the owned rollout journal. Optional Grafana queries that local TSDB | Apple Silicon, temporary loopback processes |
| Configured collection | A bounded snapshot from the operator's registered Prometheus and optional GitHub. No trace graph or causal lead from aggregates alone | Read-only source access |
| Hosted replay | Protected synthetic replay and four recorded comparisons from published aggregates | Authorized Vercel account only |

There is no external production telemetry in these demonstrations. The GitHub
deployment trial was separate. Neither demo creates deployment records.

**Quick start** from the repository root in a private terminal with uv and Python 3.12.

```sh
uv run --locked --no-dev --group live python -m aegis.live demo
```

Choose the native lab for a real monitoring walkthrough. No Docker or global
installation is needed. Use a trusted single-user Mac. The local Prometheus
read API binds to loopback without a password. The exporter requires an ephemeral
bearer. Grafana and the viewer each require a different temporary credential.

## Native lab setup

Check `uname -m` for arm64, `uv --version`, Python 3.12 availability and `df -h .`.
Allow 3 GiB for local vendor software, 1 GiB for runtime files and at least 10 GiB
additional free space. Use the verified [Prometheus distribution](https://prometheus.io/download/)
and [Grafana OSS distribution](https://grafana.com/grafana/download?edition=oss&platform=mac).
The following block creates a new private folder per installation. Retain the
printed folder path locally if opening a new shell. Omit the Grafana commands
and its launch argument for a smaller profile.

```sh
set -eu
umask 077
lab="$(mktemp -d "$PWD/.venv-stack.XXXXXXXX")"
printf '%s\n' "$lab"
(
  cd "$lab"
  curl --proto '=https' -fsSL --max-time 360 -o p.tar.gz \
    https://github.com/prometheus/prometheus/releases/download/v3.17.0/prometheus-3.17.0.darwin-arm64.tar.gz
  echo '9b104a44c145964e774e03a846a81a7021afc2647410a8d486119ca72e8523df  p.tar.gz' | shasum -a 256 --check
  mkdir prom
  tar -xzf p.tar.gz -C prom --strip-components=1
  curl --proto '=https' -fsSL --max-time 360 -o g.tar.gz \
    https://dl.grafana.com/grafana/release/13.4.0/grafana_13.4.0_47910217634_darwin_arm64.tar.gz
  echo '254f19bbc0fd3ec8a6b120ae5e5225d3f553b73e3741f1effe825e7b0d6afcf5  g.tar.gz' | shasum -a 256 --check
  mkdir grafana
  tar -xzf g.tar.gz -C grafana --strip-components=1
)
```

One command then installs the locked live dependencies locally, checks the
executables, starts the monitoring services, creates three cases and opens a
private viewer endpoint. Use the original unmodified vendor trees.

```sh
uv run --locked --no-dev --group live python -m research.experiments.stack.demo \
  --prometheus "$lab/prom/prometheus" --grafana-home "$lab/grafana"
```

Open the printed numeric loopback URL and enter the viewer file's temporary
code. Do not paste source tokens, shell output or passwords into questions.
The local Grafana username is `admin`. Use the separate dashboard password
file only on that run's numeric loopback Grafana origin. Never screen-share
either file. The viewer defaults to the last completed decision.

### A ninety-second walkthrough

1. Choose **1.1**. A customer sees slow checkout. Compare eight requests on
   each revision. Read the control and inventory columns before the conclusion.
   The suggested check isolates checkout work outside the inventory call.
2. Open the **checkout** link in Service health. Grafana should show
   `shop.checkout`, a UTC interval matching the captured cutoff and separate
   revision measurements. Return to AEGIS. Open a numbered evidence link.
3. Choose **2.1**. Both versions fail. Inspect the observed request chain and
   inventory errors. Ask **What is the counterevidence?** Release timing does
   not distinguish the two explanations.
4. Choose **3.1**. Only 80 of 96 spans arrived. Ask **What telemetry is missing?**
   This is why checking delivery takes priority over a rollback. The interface
   can export a private handoff and cannot run recovery.

### A deeper technical walkthrough

- Expand Data sources. Compare the event, arrival and decision clocks. A green
  source reports the state at that cutoff. Refresh reads a saved projection.
- Compare E1–E3 service observations, E4/E5 matched cohorts, E6 change marker,
  P1 scraped aggregates and G1 change source. The local journal records the
  controlled switch. The separate GitHub trial used the immutable commit as
  its monitored revision and kept publication time distinct.
- Inspect raw rows. Each of four gauges has the same source service and revision.
  The exporter derives them from the same OTel observations. Repeated PromQL
  steps can hold the same measurement. AEGIS counts a source timestamp once.
  The two displays share evidence and cannot independently validate each other.
- Search history by affected service. Follow only observed parent relationships.
  Compare the missing-trace case with the release. Point out the documented
  restart miss and the limit of the statistical ranking. Avoid inferring a
  population accuracy rate or time saved by real responders.
- Use **Export text** only for a private handoff. Lock the viewer. Ctrl-C stops
  this run, removes the ephemeral service data and revokes the viewer code.
  The viewer expires in 15 minutes. The previously verified signed history
  remains in owner storage under the existing 30-day access limit. A stopped
  Grafana port is no longer a valid destination. Do not reuse its links.

### Troubleshooting and removal

- **Missing or unrecognized executable.** Check the release, checksum, architecture
  and paths. Do not override macOS security restrictions or use an unknown binary.
- **No fresh data.** Check that the exporter is healthy and that a successful
  scrape is newer than the restart. Query readiness alone can reflect old data.
  Review service mapping, labels and retention. See the [source guide](INTEGRATION.md).
- **Grafana unavailable.** Leave the terminal running, use the current session
  and verify the service variable and UTC limits. A 401 requires sign-in.
  A 404 means the dashboard UID is unavailable. Do not send a viewer code to Grafana.
- **Resource stop.** Close the lab, check disk and memory pressure and retry
  without Grafana if appropriate. For removal, delete only the private vendor
  folder created above once the services have stopped. Keep evidence and
  signing material outside Git. Never copy a private archive to Vercel.

## Hosting and review boundary

The hosted frontend and function retain the seven authorized files. The [recorded walkthrough](PROTECTED_REPLAY.md) uses only previously published measurements.
The latest native workflow depends on an owner-only ledger, independent local
processes, temporary credentials and runtime storage. These native components stay local.
Keep the production alias denied, require authenticated review and verify
preview source digests before promotion. No private upload or public sharing.

**Suggested résumé wording.** Built a read-only incident investigation lab
with OpenTelemetry, Prometheus, Grafana and GitHub deployment history. Tested
restart recovery, evidence integrity and safe abstention under controlled faults.

## Compare two recorded decisions

**90 seconds for a reviewer.** Open the authenticated loopback viewer from
the native lab. The label says *Recorded replay*. This is actual controlled
traffic already captured on this computer. The local rollout journal records
the switch. GitHub history was a separate trial.

1. Choose 1.1. Read the affected services and the v2 candidate. Under **Ask
   about this decision** choose **Compare checkout revisions**. Follow E4 and
   E5 to the request counts and linked inventory observations. The control
   and child calls help test whether v2 work changed.
2. Choose 2.1. Open **Compare with an earlier decision**. The earlier window
   defaults to 1.1. Inspect inventory errors across both versions and follow
   the two evidence links. Review supporting and contradictory observations
   under **Possible explanations**. A nearby change alone proves nothing.
3. Leave the comparison open and **Export text** for a private, cited record.
   Close the comparison to export only the selected investigation. The text
   file is a convenience copy. Verify the signed source archive separately.
4. Choose 3.1. The missing inventory link makes a single explanation unsafe.
   Follow the next diagnostic check. No recovery action can run. Lock the viewer.

**For engineers.** Compare the two cutoffs, service counts, baseline and
comparison medians, time since observation at the cutoff, and observed edges.
An earlier matching symptom is a lead for review only. The viewer compares
observations from earlier cutoffs in this run and never reuses an earlier
diagnosis as ground truth. Counts and traffic mix can differ. Missing data
suppresses the median change. Search history by service and inspect individual
source observations. Switching decisions, losing connectivity or locking
clears the displayed comparison. For an evidence lookup, open **Search history and evidence**, enter a service or citation, and select the reference. **How severity is assigned** explains the trigger without asserting customer impact. See the [sealed results and trade-offs](../research/experiments/diagnostics/RESULTS.md).
