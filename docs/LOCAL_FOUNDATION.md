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

## P2 local incident replay

Fresh labs include migration 002. For a running P1 lab, apply it once with `uv run --no-sync python -m aegis.lab migrate`. The operator command takes a transaction lock and can be repeated. Use the case UUID from the smoke receipt in `uv run --no-sync python -m aegis.replay --tenant a CASE_UUID`. This operator-only command selects the lab's restricted login. A verified breach prints the durable incident UUID, including when other services lack observations. With no breach, the command prints `quiet` only if every registered service has at least one eligible latency sample at every decision cut. With incomplete coverage or no decision cuts, it exits with status 2 and an observed/expected service-window count on stderr. The Python entry point raises `InsufficientCoverage` for that outcome. A covered window may still contain individual missing samples. Read the result with the same scoped bearer through `GET /v1/incidents/{id}`. The server rechecks access and partition integrity before honoring If-None-Match.

For a case registered with `availability_basis=event_time_only`, use `.venv/bin/python -m aegis.replay --tenant a --event-time-only CASE_UUID`. The command uses the restricted reader and rechecks the case before returning a JSON summary. It reports event-time threshold crossings, case-scoped service handles, the observation digest and the number of service windows with observed latency. The operational command exits with status 2 for such an archive. Cases with measured or simulated arrivals keep the causal replay path, including its late-arrival filter. Event-time-only crossings have no measured online detection latency and create no incident.


The local detector uses the first trailing 60-second latency mean above 70 ms, evaluated every 15 seconds. Concurrent same-case replays return one ID. Trigger, sample count, detector revision and audit event commit together. The owner fixture triggered at 75 s and the equal-threshold quiet case produced zero incidents. The service ranker uses the first 60-second window as reference and diagnoses one stride after trigger when available. An immediate trigger lacks a prior reference and returns unobserved candidates. Scores use absolute mean differences in units of 1 ms, 0.01 error ratio and one request. The view carries the ordered channels, means, coverage, UTC cuts and source observation digest. These fixture scales serve the smoke test. Replay bounds are one hour, 256 services, 10,000 rows and 4 MiB per partition.

This read-only lab trusts the registered ingestor to run the detector. The database checks authority, source, candidate, cutoff, threshold and count. The API recomputes the trigger and ranking from hash-checked bytes. The ranking is derived on read. A later investigation must pin its own evidence and model revisions.

## P3 local passage reads

The existing lab migrate command also installs migration 003. The database derives the permitted cut from the incident trigger and the next available decision stride. Resource and source membership, acquisition time, half-open validity and current revocation apply before scoring and again on evidence resolution. The bounded lab fails on more than 500 eligible passages. BM25 uses k1 1.2 and b 0.75. The optional 384-dimensional dense profile uses migration 004 and the pinned local encoder. The application fuses up to twenty hits per list by reciprocal rank with constant 60 and returns up to five. See the [profile and measured limits](../research/experiments/p3/README.md).

## P3 durable trigger read

Fresh native labs provision a separate worker login per tenant. Migration 005 creates the restricted worker group and the investigation tables. For an existing lab, the operator applies `python -m aegis.lab migrate` and provisions a dedicated local login in group `aegis_worker` with the same tenant, resource and source registration as the intended reader. Keep its credentials separate from the ingestor and administrator. The migration leaves existing login credentials intact.

Run each CLI command with `AEGIS_RUN_DSN` set privately to the appropriate local Unix-socket login. An ingestor starts the local profile with `python -m aegis.investigation start INCIDENT_UUID --revision 1`. A worker runs `python -m aegis.investigation read RUN_UUID`. A reader uses `python -m aegis.investigation status RUN_UUID`. Separate CLI processes can consume the same run ID. The reader sees the stored UTC cutoff, detector, latency mean, count and observation hash. The `observed` state certifies a completed read of the stored trigger. A diagnostic claim requires its own verification step.

The database commits a reservation before reading and records the observation together with its audit event. A private lease owner and monotonic fence guard completion. The profile allows one logical read and one retry after a ten-second lease expires, within the original 90-second deadline. An expired run becomes terminal on the next worker step. Admission frees expired slots on demand. A tenant can hold two active slots across its resource scopes. The slot rows are inaccessible to runtime logins. The one-read profile makes zero model requests.

The scoped `GET /v1/runs/{id}` view exposes progress and revalidates an observed trigger against its hash-checked source partition. The verifier checks service, cutoff, latency mean, sample count and observation digest. A missing run outside the caller's scope returns 404. A missing or corrupt partition produces an abstention and suppresses the observation. For a proposed citation, the typed verifier re-resolves document revision, content digest and absolute UTF-8 byte offsets at the incident cut. An exact quotation can resolve while a claim about the incident cause still abstains. The verifier currently supports the fixed latency observation. The offline graph can publish a terminal report. Independent causal support remains open.

## Offline investigation graph

Install the locked graph extra with `uv sync --locked --extra graph`. Run the core suite with `uv run --no-sync python -m pytest -q tests` and the graph checks in a separate invocation, `uv run --no-sync python -m pytest -q tests/graph_profile.py`. The explicit file selects the optional profile.

Provision migration 006 with `python -m aegis.lab migrate`. After starting a run, give its scoped worker the local socket DSN and partition root and run `python -m aegis.investigation graph RUN_UUID --partitions /absolute/path/to/partitions`. LangGraph loads the durable run, attempts at most one reserved trigger read per delivery, verifies the observation, and publishes one terminal report. On a busy lease it returns the current read stage. A later delivery resumes from the persisted PostgreSQL row. Local tracing is disabled for this invocation. The graph has a recursion limit of eight, zero model calls and zero paid spend.

The incident detail projects the original opening at revision 1, the investigation at revision 2 and the read-only report at revision 3. The protected run and report rows preserve their own identities and the original detector revision. The audit trail links reservation and report events to the case. A verified observation can support a latency statement. The terminal cause decision in this profile is always abstention. The run endpoint recomputes signal validity on read and returns an empty action list. An expired verification deadline permits an abstained historical record only.

The v1 profile covers the fixed trigger tool. The v2 profile below adds bounded investigative reads. Dynamic tool choice, provider budgets and independent causal evidence remain open.

## HTTP submission and workflow admission

After applying migration 007, an authorized local ingestor can send `POST /v1/incidents/{id}/runs` with a bearer token, one printable ASCII `Idempotency-Key` of 1–128 characters and the body `{"profile":"offline-trigger-v1","expected_revision":1}`. A 202 receipt includes a run UUID, status URL, two read attempts, a 90-second deadline and zero model requests. Supply that run UUID to the graph worker. A fresh key must refer to an open incident at its current revision. An identical retry with the original key returns the persisted receipt after reauthorization, including after report publication. A changed request returns 409.

The database binds the hashed key to the tenant, authenticated database login, endpoint, incident, profile and expected revision. The local limit is five newly accepted HTTP keys per minute per principal. An identical retry reuses the receipt without spending another key. A tenant can occupy two slots across registered resources. Each slot for a newly admitted workflow persists through observation and verification and releases in the report transaction or upon deadline cleanup. Quota denial returns 429 with a 60-second retry hint. A subsequent attempt still checks capacity.

## Closed evidence reads

The local resolver in [read_tools.py](../aegis/read_tools.py) takes a server-selected incident and partition root and a closed UTF-8 JSON request. The three tool names and argument limits follow the [agent contract](AGENT_ARCHITECTURE.md). Window reads return event time and numeric value for one incident-scoped service handle and channel. The interval includes its start, excludes its end and excludes samples arriving after its end. The service handle is UUIDv5 of the incident UUID and the registered fixture service ID. This convention is for synthetic services and supplies no authorization.

Passage search ranks literal terms with BM25 over rows visible to the restricted PostgreSQL login at the diagnosis cut. The reviewed allowlist binds text, revision, offset and times to the pinned headed fixture. Search returns handles. After serialization, a search rechecks the reviewed candidate set that determined its ranking, and a handle read rechecks the referenced passage. If the scoped rows changed, the worker reports the tool as unavailable and discards the serialized response. A response contains at most 16,384 serialized UTF-8 bytes including provenance, a content digest and an explicit truncation flag. Its evidence ID identifies the response. A passage item's evidence reference identifies the stored passage. The offline resolver does not require an encoder or a model. Semantic search quality remains covered only by the separate [pilot](../research/experiments/p3/README.md).

## Offline evidence graph

After migration 008 the same HTTP endpoint accepts `offline-evidence-v2`. It allows up to two trigger attempts and three additional reads within the original 90-second deadline. Model requests remain zero. Use the existing graph CLI with the returned run ID. The profile reads the trigger's latency window, searches for the literal term `latency` and resolves the first reviewed passage when one is available. A missing passage ends retrieval. The independent trigger verifier still decides observation support and the causal report abstains.

PostgreSQL commits one reservation per run and tool and fences completion. A read runs in a read-only child process with a time limit of ten seconds or the remaining run time, whichever is shorter. A redelivery during an active reservation returns the current state. Redelivery after an expired reservation records an unavailable read and proceeds to verification. Completed reads reuse their receipt. The database stores the scoped worker's response digest and the optional passage handle for resumption. This digest records the worker's result. It supplies no independent evidence of causation. The status endpoint counts trigger and registry attempts. V1 keeps its two-attempt receipt and graph version.

## Register the synthetic runbooks

In the initialized socket-only lab, run `.venv/bin/python -m aegis.lab migrate` followed by `.venv/bin/python -m aegis.lab runbooks --tenant a`. Choose `b` to register the same reviewed fixture separately for the other tenant. The operator command accepts only the pinned six-passage fixture. It uses the selected lab tenant's registered resource and source and writes the six immutable identities and one timestamped corpus receipt in a transaction. The passage validity and acquisition dates are the fixture's simulated clock. The registration timestamp is the database's actual clock.

Repeating the command verifies all six rows. A missing, altered or revoked row, or a legacy copy under a conflicting identity, stops the registration and rolls back the transaction. The loader serializes concurrent invocations for the same scope. The local administrator remains trusted. Runtime principals receive no direct write grant.
