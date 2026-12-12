# Reproduction guide

Use the [walkthrough](../../../docs/STACK.md) for routine review.
[Protocol](PROTOCOL.md) · [Negative result and follow-up](RECOVERY.md) ·
[Measured outcomes](RESULTS.md)

## Provenance and isolation

- Run under an unprivileged Apple Silicon account. Check the official archive
  digests in the walkthrough before extraction. Only operator-controlled
  local binaries and fresh scratch paths may be passed to research commands.
  The demo additionally checks executable hashes. Do not disable platform
  execution policy. Keep unpacked files private and outside commits.
- The original sustained tree was frozen at `6059b34`. Diagnostic capture
  and scoring were frozen at `81a6684`. The focused correction was `c30aed9`.
  Current code uses the corrected readiness rule. Previously recorded studies
  remain immutable. The bootstrap revision for the local checkout implementation
  was `72db972`. Verify the workload and instrument modules still match it
  before reproducing. A code change requires a new provenance record.
- Signed inputs and keys stay under separate owner-only storage. The existing
  reader enforces a 30-day access limit. Do not publish any archive, task
  assignments, tokens, access URLs, screenshots or signing material.
- The study and demo are different. Do not rerun a scored case to replace an
  unfavorable outcome. The following capture commands are for a separately
  approved new reproduction. Use only new directories. Exit on a budget stop.

## Commands

Use Python 3.12 and the locked live environment from the root of the matching
checkout. Set `lab` as in the walkthrough and `private` to a new absolute private
directory outside the repository. Review disk, swap and available memory first.

```sh
umask 077
uv sync --locked --no-dev --group live
uv run --no-sync python -m research.experiments.stack.sustain \
  "$lab/prom/prometheus" "$private/load" "$private/sustained"
uv run --no-sync python -m research.experiments.stack.report \
  "$private/sustained" "$RUN_UUID"
```

The read-only summary command was added after the frozen workload. Run it
from the current branch, substituting the locally printed study identifier.
It verifies each resource chunk and reconstructs all 60 signed reader records.

```sh
uv run --no-sync python -m research.experiments.stack.capture \
  "$lab/prom/prometheus" "$private/scrapes" "$private/cuts"
uv run --no-sync python -m research.experiments.stack.score \
  "$private/cuts" "$CAPTURE_UUID"
uv run --no-sync python -m research.experiments.stack.recovery \
  "$lab/prom/prometheus" "$private/restart" "$private/check"
```

The scorer writes judgments and runs the compatibility rehearsal once. A
nonzero exit preserves failed conditions. The last command uses a separate
fresh canary and includes intentional malformed recording fixtures and an
over-limit scrape. Never point these scripts at a shared host.

## Provider trial and browser checks

The read-only product never creates GitHub events. An authorized operator with
deployment-write permission must first check for deployment-triggered workflows
and approvals in the owned repository. For this trial there was only push and
PR CI. The operator used the authenticated GitHub CLI separately from AEGIS.

1. Stage the accepted revision in a fresh isolated directory. Verify the
   workload and instrumentation byte-for-byte. Choose one transient local
   checkout environment. Request deployment of that exact SHA with automatic
   merging and production status disabled. Keep required checks.
2. Launch the staged `Workload` process. Make a v2 request with a genuinely
   unavailable local inventory. Require three linked error-free service
   responses for admission. On failure record failure, stop the process
   and preserve the receipt. Start a new deployment attempt and new process
   with inventory restored. Record success only after actual admission.
3. For the checkout series, use the deployment SHA label for the admitted
   v2 traffic and v1 for controls. Send two healthy warmups and two
   four-order matched bursts with an 84 ms lookup on v2. Repeat the pattern
   with inventory unavailable across revisions. Scrape the gauges, read
   deployment and status history with the existing adapter and seal each
   as-of aggregate in one session. Terminate locally before marking inactive.
   Disable automatic inactivation of unrelated deployments on all updates.
4. Read both one-item pages, compare distinct IDs and SHA values, review
   quota headers and verify the status before publication, during service and
   after teardown. No API token belongs in command-line arguments or reports.
5. For a no-write review, run the native demo. Select 1.1. Verify the link's
   service, from and to against the panel query and the dashboard's timezone.
   Confirm anonymous denial and unknown UID handling on the owned instance.
   For browser automation point `AEGIS_PLAYWRIGHT` to an installed Playwright
   module and `AEGIS_TEST_CHROME` to the Chrome executable. Run the following
   only against the current viewer with its freshly generated code file.

```sh
node research/experiments/stack/browser.mjs "$VIEWER_ORIGIN" < "$VIEWER_CODE_FILE"
```

The script checks the rendered local viewer. It does not automate Vercel,
supply a Grafana password, or create a deployment. The separately recorded
Grafana and GitHub acceptance checks require the actual operator permissions.
