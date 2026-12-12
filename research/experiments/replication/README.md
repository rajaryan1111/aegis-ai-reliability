# Reproduce the cross-architecture experiment

[Preregistration](PROTOCOL.md) · [All results, including failures](RESULTS.md)
· [Operator walkthrough](../../../docs/PROTECTED_REPLAY.md)

For a separately planned replication, use the locked Python environment on
Apple Silicon and the [verified Prometheus binary](../../../docs/STACK.md#native-lab-setup).
Use the repository root and an unprivileged account. Set lab to the absolute
path used in the native setup. No Grafana, cloud, credentials or model needed.

```sh
uv sync --locked
umask 077
private=$(mktemp -d "$HOME/AEGIS-private/xr.XXXXXXXX")
split=development
.venv/bin/python -m research.experiments.replication.capture "$split" \
  "$lab/prom/prometheus" "$private/runtime-$split" "$private/$split"
.venv/bin/python -m research.experiments.replication.score "$private/$split" \
  > "$private/$split.json"
```

Review the wiring, repeat the two module commands with split=validation,
then freeze the code and protocol before split=sealed. Use new paths and
a single schedule. A nonzero scoring exit with "Failed research gates
retained" preserves the signed judgment. Investigate other failures separately.
Do not rerun to replace outcomes. Restore offline with `open_run` and `review`
in score.py and verify the signed judgment against the returned fields except
rows. The archive contains private keys, times, answers and observations.
Keep it local under the private evidence retention policy.

To test recorded navigation, run the loopback handler from
`research.experiments.resilience.browser_lab` under wsgiref.simple_server
on 127.0.0.1 and point `node research/experiments/replication/hosted.mjs`
at its HTTP origin. The test expects an existing Playwright module and
sandboxed Chrome via AEGIS_PLAYWRIGHT and AEGIS_TEST_CHROME. It rejects
remote targets. The deployed bundle includes neither test nor capture tools.
