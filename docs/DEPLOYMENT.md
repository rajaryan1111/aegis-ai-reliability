# Deployment profiles and release procedure

The implementation branch supports the native lab and scoped offline investigation. The admission criteria below govern additional profiles. [Native lab](LOCAL_FOUNDATION.md) · [Phase status](../TRACKER.md)

| Planned profile | Exposure and dependencies | Admission evidence |
|---|---|---|
| Local development | Loopback UI/API, native PostgreSQL/pgvector, one worker. Pin Python 3.12; run ML jobs separately. | Clean lock, migration/restore, T01/T09 and measured memory |
| Offline evaluation | Immutable manifest, single sequential CPU/MPS process, no external model by default | Reproduce eligible case and features, record seed, artifact digests and cost cap |
| Live demonstration | Isolated target, independent observer and restricted runner in dedicated network; API/worker cannot reach target control endpoint | Docker VM or equivalent measured separately, audited role and network tests, T10–12/17, fresh observer measurements |
| Public replay | Static allowlisted aggregate JSON and UI assets served without private endpoints or provider credentials | License review, canary scan, explicit replay label, disconnected playback and absent write paths |
| Production | Needs workload, tenancy, availability and recovery requirements from actual operators | Separate design and authorization |

After implementation, configure a pinned manifest of image/weight/config digests, data root, connection secrets, identity issuer/audience, egress policy, quotas and telemetry endpoint. Validate without echoing secret values. Start datastore, migration under separate role, observer, API and read-only worker; health-check each before enabling a scoped runner. Halt on incompatible schema, missing policy, disk reserve breach or unavailable observer. Log a versioned startup receipt.

The current Ubuntu workflow installs the locked graph profile, runs core and graph tests and conditionally qualifies changed Linux encoder packaging on push. The model and pgvector suites, lint, type and security checks have separate local evidence. Release requires review, artifact provenance and sanitized builds. Back up database, partitions, indexes' source manifests and signing configuration separately. In a clean restore, verify digests and revocations, reconcile pending leases and dispatched receipts, and prove no duplicate effects before reopening writes. Initial lab restore objective ≤60 minutes, maximum data loss ≤24 hours, tested against actual backup cadence. [CI workflow](../.github/workflows/foundation.yml) · [Budget and profiles](COST_AND_RESOURCE_BUDGET.md)
