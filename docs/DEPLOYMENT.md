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

## P4 host assessment · 9 December 2026

Read-only host inspection confirmed Mac15,12, ARM64, eight logical cores, 8 GiB RAM and hardware virtualization support. No Docker, Compose, Podman, Colima, Lima, OrbStack, Multipass or QEMU CLI was found on PATH. The Docker socket symlink had no live socket target. Available disk varied during review from 12.8 GiB to 8.4 GiB, below the 10 GiB reserve at the lower sample. The full upstream demo alone requests roughly 14 GB of disk before the project reserve. This Mac remains unqualified for live P4. A smaller fixture may fit after capacity and confinement are demonstrated. [Host audit](../research/verification/HARDWARE_AUDIT.md) · [Budget](COST_AND_RESOURCE_BUDGET.md)

After the P3 decision, the zero-purchase option is an already-owned or explicitly loaned dedicated lab machine with an existing isolated runtime, adequate spare capacity and permission for a disposable synthetic target. A local dedicated VM on this Mac is a second candidate if sufficient disk becomes available and the VM, observer and load fit while preserving the reserve. Measure ten-minute load, peak memory, swap and free disk. Demonstrate target confinement, distinct runner and observer identities, audit, restore, reconcile and separately approved rollback before live admission. If neither host qualifies, continue offline replay. The current protocol permits maintaining that offline path and reviewing contracts. P4 implementation requires reviewed P3, P5 requires P4, and P6 requires P1–P5. [Roadmap](PHASES.md) · [Acceptance cases](TEST_PLAN.md)

### Read-only preflight and post-gate implementation sequence

Run `python3 research/experiments/feasibility/host_preflight.py .` on the candidate volume. It samples free space and checks the executable search path without contacting a daemon. A positive disk margin leaves VM, application and working-space costs to measure. Qualification requires separate on-host evidence. [Resource budget](COST_AND_RESOURCE_BUDGET.md)

| After reviewed P3 | Interface and reproducible acceptance scenario |
|---|---|
| Policy and operator review · T10 | Offer the exact registered proposal to an independent scoped approver. Exercise decline, an expired grant, changed generation or policy, and duplicate consumption. Check the transaction for a single outbox entry only on valid consent. |
| Runner and audit · T11 | Use one owned synthetic target with a known generation. Interrupt before and after its target-local commit. Reconcile the dispatch key and receipt, count effects and verify that the runner cannot access the host or external network. |
| Independent observer and rollback · T12 | Capture the specified pre-action baseline and degraded minute. Evaluate the three fresh post-action windows. Exercise sustained health, insufficient traffic and a successful action receipt with unhealthy telemetry. Require a new grant bound to the stored prior value and a fresh verdict for rollback. |
| Host and recovery · T17 | On an approved isolated host, measure ten-minute resource usage with reserve, restore a clean backup and reconcile pending work. Retain both healthy and unresolved cases and their audit history. |

The existing policy, state and test contracts define the implementation boundaries. P4 product code and live trials await the P3 decision. [Security](SECURITY.md) · [State transitions and observer thresholds](APP_FLOW.md) · [Tests](TEST_PLAN.md)

The 10 December inventory found no candidate runtime command or matching local application bundle, and no separate mounted data volume. The approved cache cleanup left 9.688 GiB immediately after the final deletion. A subsequent 15.46 GiB sample admitted the native P3 lab. P4 still needs a confined runtime, independent observer and measurements under load. The inventory covers this Mac only. An owner can nominate a machine they control and run the read-only preflight on its intended data volume.

For a future qualification, retain the following evidence with the corresponding [threat-model cases](THREAT_MODEL.md). These are test specifications awaiting implementation and observation.

| Boundary | Evidence to retain with the run |
|---|---|
| Approver to outbox (T10) | Record proposal digest, scope, policy version, generation, grant decision and outbox count. Show zero dispatches on rejection and exactly one on a valid retry. |
| Runner to disposable target (T11) | Link dispatch key, target-local receipt and effect count across the two crash points. Record the confinement checks under the actual runner identity. |
| Observer to verdict (T12) | Retain timestamped baseline and post-action windows, traffic counts, observer identity and verdict. Show an unresolved case despite a successful runner receipt. Link any rollback to separate consent and a fresh independent observation. |
| Restore and reconciliation (T17) | Retain resource samples, backup identity, restored generation, pending dispatch state and reconciled effect count before reopening writes. |

The follow-up at the d5d9044 study checkpoint measured 14.11 GiB free, leaving 4.11 GiB above the reserve before guest storage or workload growth. The Mac reports hardware virtualization support and has Apple's Virtualization framework. Checks of 15 runtime commands, the known application bundles and standard Lima, Colima, Tart, Podman and Apple container state locations found no installed guest candidate there. These checks cover known project runtime locations only. Apple's Linux VM example requires an ARM-compatible guest image and a VM configuration. A user-identified existing guest or an already-owned dedicated machine is a candidate for the on-host checks above. Installation, live operation and qualification remain pending. [Apple's Linux VM procedure](https://developer.apple.com/documentation/virtualization/running-gui-linux-in-a-virtual-machine-on-a-mac)
