# Independent replication kit

[Prospective protocol](PROTOCOL.md) · [Prior failures](../replication/RESULTS.md)
· [Controlled reader](../../../docs/READER_QUALIFICATION.md)

Use an unprivileged account on a single-user Apple Silicon Mac with 8 GB RAM,
10 GiB free, Python 3.12 and uv. The collector uses macOS pressure, swap and
process accounting. No remote target, credentials, model, Grafana or
Prometheus installation is needed. A new investigator should record the
checkout SHA, OS, hardware and lock hash before acquisition. Inspect the
protocol, preserve the exact schedule policy and use a fresh local account
or machine. Never copy another operator's private archive into the run.

```sh
umask 077
git rev-parse HEAD
shasum -a 256 uv.lock
uv sync --locked
.venv/bin/python -m pytest -q tests/test_completion.py tests/test_replication.py
.venv/bin/python -m research.experiments.completion.study capture development
.venv/bin/python -m research.experiments.completion.study capture validation
```

Record wiring results and freeze the source and scoring rules before
executing the single sealed acquisition.

```sh
.venv/bin/python -m research.experiments.completion.study capture sealed
.venv/bin/python -m research.experiments.completion.study verify sealed
```

Each split reserves a new directory under ~/AEGIS-private/completion-study.
Output is one JSON object. Before and after refer to paired first decisions.
Fractions contain numerator, denominator and Wilson interval. Family and graph
pairs are counts of correct first decisions. Median milliseconds include
switch-to-answer and compute with communication. A false gate returns a
nonzero status after preserving scores. An acquisition error is distinct
from a scientific failure. Preserve both and stop. Verify reads only, checks
the signed plan, SHA-256 per admitted cut, signed receipt and final aggregates,
and requires deterministic agreement for each saved decision.

Only generated HTTP orders and imposed laboratory waits are permitted.
Fault names and future arrivals are excluded from inference. This is process
separation on one trusted host. Local HMAC protects evidence under the
operator's key. It cannot establish independence from that operator. Keep
keys, per-case data, plans and raw results private for at most 30 days.
Share only reviewed aggregate findings. An independent investigator must
generate a new schedule and publish their own measured results.

## Separate recovery qualification

The opt-in test needs the existing local PostgreSQL and OpenSSH test
prerequisites. Never run with a production target. It creates its own
temporary database, disposable test signer and numerical loopback server.

```sh
AEGIS_FIXTURE_CLOCK=real .venv/bin/python -m pytest -q tests/controlled_qualification.py
```

The ten-minute test uses real time and preserves local evidence under
~/AEGIS-private/completion-fixture. Its same-account observer is weaker than
the isolated native observer. For existing stopped native trials obtain a
trusted journal SHA-256 and the enrolled guest configuration digest from
the evidence custodian. Use an absolute trial path and keep stdout private.

```sh
.venv/bin/python -m research.experiments.completion.review "$trial" "$journal_sha" "$guest_sha"
```

The review checks observation signatures, audit chain, receipt binding and
observer verdicts without contacting a guest. It does not reissue, approve
or dispatch an action. It does not revalidate an owner signature from a
digest alone. For exact owner authorization see the [enrolled guest
procedure](../p4/README.md).
