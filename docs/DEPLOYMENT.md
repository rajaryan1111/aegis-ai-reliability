# Deployment profiles and release procedure

The branch contains research scripts only. [Dataset commands](../research/experiments/datasets/README.md) · [Feasibility commands](../research/experiments/feasibility/README.md)

| Planned profile | Exposure and dependencies | Admission evidence |
|---|---|---|
| Local development | Loopback UI/API, native PostgreSQL/pgvector, one worker. Pin Python 3.12; run ML jobs separately. | Clean lock, migration/restore, T01/T09 and measured memory |
| Offline evaluation | Immutable manifest, single sequential CPU/MPS process, no external model by default | Reproduce eligible case and features, record seed, artifact digests and cost cap |
| Live demonstration | Isolated target, independent observer and restricted runner in dedicated network; API/worker cannot reach target control endpoint | Docker VM or equivalent measured separately, audited role and network tests, T10–12/17, fresh observer measurements |
| Public replay | Static allowlisted aggregate JSON and UI assets served without private endpoints or provider credentials | License review, canary scan, explicit replay label, disconnected playback and absent write paths |
| Production | Needs workload, tenancy, availability and recovery requirements from actual operators | Separate design and authorization |

After implementation, configure a pinned manifest of image/weight/config digests, data root, connection secrets, identity issuer/audience, egress policy, quotas and telemetry endpoint. Validate without echoing secret values. Start datastore, migration under separate role, observer, API and read-only worker; health-check each before enabling a scoped runner. Halt on incompatible schema, missing policy, disk reserve breach or unavailable observer. Log a versioned startup receipt.

CI builds from a clean lock, verifies provenance and hashes, runs lint, types, tests, secret/security scans and fixtures, then builds the replay or container artifacts under minimal credentials. Require review before release. Back up database, partitions, indexes' source manifests and signing configuration separately. In a clean restore, verify digests and revocations, reconcile pending leases and dispatched receipts, and prove no duplicate effects before reopening writes. Initial lab restore objective ≤60 minutes, maximum data loss ≤24 hours, tested against actual backup cadence. [Budget and profiles](COST_AND_RESOURCE_BUDGET.md)
