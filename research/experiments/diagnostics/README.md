# Reproduce a separate read-only study

[Owner approval and protocol](PROTOCOL.md) · [Outcome and limitations](RESULTS.md)

Use the locked Python environment and Apple Silicon Prometheus binary from
[the native lab](../../../docs/STACK.md#native-lab-setup). Skip Grafana.
Run as a regular user with at least 10 GiB free. Keep the vendor binary
outside source control. The diagnostic controller requires the exact build
digest and binds only to numeric loopback. No company or hosted traffic.
Read the protocol before using these commands. Do not reuse an earlier run
directory, key, schedule, trial input or report as new evidence.

```sh
set -eu
umask 077
uv sync --locked
bin="$lab/prom/prometheus"
scratch="$(mktemp -d)"
root="$(mktemp -d "$HOME/AEGIS-private/new-study.XXXXXXXX")"
for split in validation sealed; do
  uv run --no-sync python -m research.experiments.diagnostics.capture \
    "$bin" "$scratch/$split" "$root/$split" "$split"
  uv run --no-sync python -m research.experiments.diagnostics.score \
    "$root/$split" > "$root/$split.json"
done
uv run --no-sync python -m research.experiments.diagnostics.access \
  "$bin" "$root/access" > "$root/access.json"
```

Create the owner-only AEGIS-private parent first if absent. Use a different
fresh subdirectory per study. A full capture needs minutes. Stop on a monitor
failure, pressure stop or failed score. Preserve failures. The identity of
the owned service code is the PR #16 base. Require an unchanged instrumented
application for this protocol. Revisions are locally switched in that code.
The official API is unauthenticated on loopback. The lifecycle fixture puts a
separate local test authority in front of one exact bounded GET. It uses
macOS OpenSSL for an ephemeral untrusted lab certificate. No root installation,
trust-store edits or real credentials. It never forwards a bearer upstream.

A run index signs its list of batch IDs. Each receipt binds inputs, snapshots
and projected results. The separate scorer calls restore before judging.
The signed judgments are write-once. For read-only review, verify the saved
judgments with the index archive key and restore each batch with its own
key. Keep scratch at most 24 hours after verification. The archive reader
refuses records aged 30 days. The owner must also remove expired files and
keys under the retention policy. No remote storage is configured by this lab.

For the viewer, follow [the demonstration](../../../docs/STACK.md#compare-two-recorded-decisions).
The existing `research/experiments/stack/browser.mjs` takes the local origin
as its first argument and the temporary viewer code on stdin. Run only against
the three-case unscored native walkthrough. Use existing Playwright and Chrome
paths through AEGIS_PLAYWRIGHT and AEGIS_TEST_CHROME. Private screenshots
are optional and require AEGIS_CAPTURE_DIR pointing to an owner-only folder.
Keep that directory outside the repository. Use the [separate responder
procedure](../responders/README.md) with fresh materials.
