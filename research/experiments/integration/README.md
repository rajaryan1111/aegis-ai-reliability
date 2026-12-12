# Industry integration and user experience · approval and acceptance plan

The owner approved this separate milestone on 12 December 2026 from `cbec674ec9d823f0f8cda835d5bf491319305dde` after PR #14. It covers roadmap 06–08 plus the bounded investigation workspace, observed topology, local evidence questions and history in this request. No new write authority, hosted change, participant recruitment, pilot, external telemetry transfer or change to P0–P7 and prior study decisions.

## Before measurement

1. Test adapter contracts against owned HTTP peers, including denial, malformed input, retry limits, stale or missing recordings, unsafe destinations and conflicting release metadata. Implement only fixed read paths. No new server installation. Test GitHub availability separately from the owned deployment fixture.
2. Extend the authenticated viewer with source and setup help, observed dependencies, evidence inspection, history, cited questions and export. Keep both earlier CLIs and decision bytes replayable. Test private scope, corrupt records, conditions and time boundaries.
3. Freeze the new controller and scorer before one serial capture of fresh HTTP traffic. Reuse existing instrumentation. Use 16 baseline and 16 matched checkout requests per case. Vary the wait magnitudes from the previous lab. Record Prometheus window gauges from measured spans. Serve them through the owned range API and expose explicitly simulated GitHub deployment metadata. No user payload or condition name enters the decision engine. Do not represent these peers as vendor installations.
4. Require a release lead on isolated checkout v2 delay, inventory on an unrelated shared failure and cascading latency plus errors, no incident on healthy and occasional noise. Require abstention for missing inventory, delayed delivery before revision two, incorrect or incomplete deployment context, source outage and stale metrics. Reordered late observations may only change the next version. Record all misses and first-cut decisions. Verify archived equality in a fresh process. Never refit or rerun a scored case to obtain a pass.
5. Exercise the [preregistered three-arm comparison](../responders/PROTOCOL.md) with first cuts from the fresh release, shared failure and incomplete case. No humans have been enrolled. Require counterbalancing, role-separated files, deliberate error accounting and no factual claims about human speed.
6. Observe actual Chrome journeys including authentication, themes, small screens, status, questions, search, references, export and failures. Record actions and automated timing. Compare earlier journeys on the same tasks where a comparable path exists. Report unavailable tasks, avoid treating a new capability as saved time.
7. Run the repository profiles, audit gates, targeted static checks, pull request and final main CI. Preserve the seven-file synthetic replay and rollback boundary. A provider access failure is a documented external limitation.

## Budget

Target the 8 GiB M3, one application chain and evaluator, one Chrome session, no model downloads or paid services. Reserve at least 10 GiB disk. Keep inherited process cap of 512 MiB for capture, 32 MiB evidence, 180 seconds per lab session and a 2 GiB sampled aggregate RSS stop across the demonstration process tree. Measure summed process CPU, memory, profile and evidence growth, elapsed duration and system swap during active browser use alongside collection. Include child processes and state what is excluded. Shut down owned listeners and the disposable browser. Use locked packages for tests in separate profiles. Preserve failed attempts privately.

## Reproduce in a fresh approved environment

[Observed results](RESULTS.md) · [Demo and configuration](../../../docs/INTEGRATION.md)

Use the existing Python 3.12 lock, Node 24, installed Chrome and Playwright. Set AEGIS_PLAYWRIGHT to the existing module directory and AEGIS_TEST_CHROME to the browser executable. On an authorized Mac with private local storage, the following sequence creates and checks a new lab capture. Substitute the printed UUID. Each grade writes a new private record exclusively. Do not run it again to alter a score.

```sh
uv sync --locked
uv run --no-sync python -m pytest -q tests/test_sources.py tests/test_workspace.py tests/test_industry.py tests/test_responders.py
uv run --no-sync python -m research.experiments.integration.trial capture
uv run --no-sync python -m aegis.live verify RUN_UUID
uv run --no-sync python -m research.experiments.integration.trial grade RUN_UUID
uv run --no-sync python -m aegis.live view RUN_UUID
```

For a local rendered check set LOCAL_ORIGIN to the numeric printed origin without a trailing slash and PRIVATE_CODE_FILE to the temporary file path. Never include its content in commands or records.

```sh
node research/experiments/integration/browser.mjs "$LOCAL_ORIGIN" < "$PRIVATE_CODE_FILE"
node research/experiments/controlled/browser.mjs "$LOCAL_ORIGIN" < "$PRIVATE_CODE_FILE"
```
