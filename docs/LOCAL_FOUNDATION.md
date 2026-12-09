# Native foundation

Use a non-root OS account, Python 3.12, uv and PostgreSQL 16 server binaries (`initdb`, `pg_ctl` and `postgres` on PATH). The dedicated lab uses a private Unix socket, SCRAM passwords and loopback-only HTTP. It needs no Docker engine, hosted inference or existing database. Keep the checkout path short enough for a Unix socket. Preserve 10 GiB of free space.

```sh
uv sync --locked --python 3.12
uv run --no-sync python -m pytest -q
uv run --no-sync python -m aegis.lab init
AEGIS_API_CONFIG="$PWD/.aegis/api.json" uv run --no-sync uvicorn aegis.api:create_app --factory --host 127.0.0.1 --no-proxy-headers --no-access-log
```

From a second terminal run `uv run --no-sync python scripts/smoke.py` to ingest and replay the registered synthetic fixture. Stop the HTTP process with Ctrl-C and stop PostgreSQL with `uv run --no-sync python -m aegis.lab stop`. For later sessions use `python -m aegis.lab start` inside the same environment, then restart the API. Initialization refuses an existing state directory. Preserve failed or partially initialized state for diagnosis. A fresh checkout creates an independent lab.

The owner-controlled, Git-ignored `.aegis/` directory contains credentials, site configuration, immutable partitions and PostgreSQL files. Keep it private to the operator. The API config holds restricted service connections only. Privileged provisioning and evaluation are operator tasks. The local service-principal bearer flow is for this single-operator lab; remote exposure and human OIDC access remain gated. Successful P1 ingestion records an incident-ready snapshot. Detection, model-driven diagnosis, approval and target mutation belong to later phases.

## P1 evidence and limits

The project fixture was created for AEGIS by Codex. Its 48 simulated observations span two opaque services and three channels. The manifest records automated contract validation. The separate label file is for evaluator seeding only. Git readers can inspect this synthetic test answer. The runtime enforces label isolation through distinct database privileges and an allowlisted observation schema. No secret or real incident data belongs in this repository.

An authorized import validates the versioned registration and content digest, preserves missing and zero values, publishes a tenant-local Parquet object and commits case, job and audit state atomically in PostgreSQL. A rejected registered artifact leaves only its manifest digest, scoped identity, time and safe reason in quarantine. A failed database transaction can leave an unreferenced content-addressed file. Retain it for verified retry. Future collection must check all references after a grace period.

On the M3, a fresh Python 3.12.4 install from the locked wheel cache passed 25 tests in 9.78 seconds. The test process peaked at 127,696,896 bytes RSS with zero reported swaps. This excludes aggregate backend and OS memory. Four real loopback imports spanning both a database and API restart returned the same case/job receipt. The test-only databases and servers were retired. The API and database checks ran with host permission for PostgreSQL shared memory. Native integration covers the lab identities only. Future gates include hosted authentication, external audit anchoring, retention/backup expiry, retrieval, graph and live action controls.
