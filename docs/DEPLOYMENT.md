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

After the P3 decision, the zero-purchase option is an already-owned or explicitly loaned dedicated lab machine with an existing isolated runtime, adequate spare capacity and permission for a disposable synthetic target. A local dedicated VM on this Mac is a second candidate if sufficient disk becomes available and the VM, observer and load fit while preserving the reserve. Measure ten-minute load, peak memory, swap and free disk. Demonstrate target confinement, distinct runner and observer identities, audit, restore, reconcile and separately approved rollback before live admission. If neither host qualifies, continue offline replay. The approved exceptions allow offline P4 simulation and a read-only P5 view of synthetic evidence. P4 acceptance requires reviewed P3, P5 acceptance requires P4, and P6 requires P1–P5. [Roadmap](PHASES.md) · [Acceptance cases](TEST_PLAN.md)

### Read-only preflight and post-gate implementation sequence

Run `python3 research/experiments/feasibility/host_preflight.py .` on the candidate volume. It samples free space and checks the executable search path without contacting a daemon. A positive disk margin leaves VM, application and working-space costs to measure. Qualification requires separate on-host evidence. [Resource budget](COST_AND_RESOURCE_BUDGET.md)

| After reviewed P3 | Interface and reproducible acceptance scenario |
|---|---|
| Policy and operator review · T10 | Offer the exact registered proposal to an independent scoped approver. Exercise decline, an expired grant, changed generation or policy, and duplicate consumption. Check the transaction for a single outbox entry only on valid consent. |
| Runner and audit · T11 | Use one owned synthetic target with a known generation. Interrupt before and after its target-local commit. Reconcile the dispatch key and receipt, count effects and verify that the runner cannot access the host or external network. |
| Independent observer and rollback · T12 | Capture the specified pre-action baseline and degraded minute. Evaluate the three fresh post-action windows. Exercise sustained health, insufficient traffic and a successful action receipt with unhealthy telemetry. Require a new grant bound to the stored prior value and a fresh verdict for rollback. |
| Host and recovery · T17 | On an approved isolated host, measure ten-minute resource usage with reserve, restore a clean backup and reconcile pending work. Retain both healthy and unresolved cases and their audit history. |

The existing policy, state and test contracts define the implementation boundaries. The P3 decision gates live trials. The offline simulation exercises these contracts on disposable data. [Security](SECURITY.md) · [State transitions and observer thresholds](APP_FLOW.md) · [Tests](TEST_PLAN.md)

The 10 December inventory found no candidate runtime command or matching local application bundle, and no separate mounted data volume. The approved cache cleanup left 9.688 GiB immediately after the final deletion. A subsequent 15.46 GiB sample admitted the native P3 lab. P4 still needs a confined runtime, independent observer and measurements under load. The inventory covers this Mac only. An owner can nominate a machine they control and run the read-only preflight on its intended data volume.

For a future qualification, retain the following evidence with the corresponding [threat-model cases](THREAT_MODEL.md). These are test specifications awaiting implementation and observation.

| Boundary | Evidence to retain with the run |
|---|---|
| Approver to outbox (T10) | Record proposal digest, scope, policy version, generation, grant decision and outbox count. Show zero dispatches on rejection and exactly one on a valid retry. |
| Runner to disposable target (T11) | Link dispatch key, target-local receipt and effect count across the two crash points. Record the confinement checks under the actual runner identity. |
| Observer to verdict (T12) | Retain timestamped baseline and post-action windows, traffic counts, observer identity and verdict. Show an unresolved case despite a successful runner receipt. Link any rollback to separate consent and a fresh independent observation. |
| Restore and reconciliation (T17) | Retain resource samples, backup identity, restored generation, pending dispatch state and reconciled effect count before reopening writes. |

The follow-up at the d5d9044 study checkpoint measured 14.11 GiB free, leaving 4.11 GiB above the reserve before guest storage or workload growth. The Mac reports hardware virtualization support and has Apple's Virtualization framework. Checks of 15 runtime commands, the known application bundles and standard Lima, Colima, Tart, Podman and Apple container state locations found no installed guest candidate there. These checks cover known project runtime locations only. Apple's Linux VM example requires an ARM-compatible guest image and a VM configuration. A user-identified existing guest or an already-owned dedicated machine is a candidate for the on-host checks above. Installation, live operation and qualification remain pending. [Apple's Linux VM procedure](https://developer.apple.com/documentation/virtualization/running-gui-linux-in-a-virtual-machine-on-a-mac)

### Candidate selection and qualification record

Select Apple container 1.7.1 for this M3 on macOS 26.1. Its signed package is 169,630,704 bytes (161.8 MiB). Lima 2.3.1 offers a 52,824,492-byte Darwin ARM64 archive (50.4 MiB). These figures measure downloads only. Neither bounds installed or peak allocated space. The sample before staging was 13.91 GiB available, 3.91 GiB above reserve. [Apple release](https://github.com/apple/container/releases/tag/1.7.1) · [Lima release](https://github.com/lima-vm/lima/releases/tag/v2.3.1)

| Qualification concern | Apple container | Lima VZ |
|---|---|---|
| Compatible isolation | Lightweight Linux VM per container on Apple silicon. Prefer one prebuilt ARM64 fixture per trial. | ARM64 Linux guest on Apple's Virtualization framework. Processes in one guest share that boundary. |
| Memory and CPU | Defaults of 1 GB and four CPUs per container. Request 1 GiB and one CPU for the first fixture. Avoid a separate builder VM. | Configure guest memory and vCPUs explicitly. Guest init and any container service share that guest allocation. Compare measured peak host footprint under identical load. |
| Storage | Kernel, base layers, writable sparse root, staging and restore copy all consume host storage. Sparse files may retain blocks after guest deletion. | Guest image, sparse data disk and a stopped restore copy need separate allocation budgets. Defaults may exceed available space under load. |
| Security | Inspect resolved mounts, capabilities, identity, root writability and networking. Keep host directories, control socket, agents and credentials out of the guest. | Default templates may add host mounts. Inspect the merged instance configuration for mounts, forwards, agents and networks. Explicitly isolate the observer from the runner. |
| Recovery | Recreate a disposable root from pinned artifacts, restore application data and verify the retained audit checkpoint and receipts. | Restore a clean stopped guest or an explicit backup copy, verify application records and reconcile pending receipts. Neither disk restore authorizes a compensating action. |

[Apple resource accounting](https://github.com/apple/container/blob/1.7.1/docs/resource-usage.md) · [Lima VZ](https://lima-vm.io/docs/config/vmtype/vz/) · [Lima configuration](https://lima-vm.io/docs/config/)

For the separately authorized installation, require the release SHA-256 b6739caf3d47ca53a78f1a7edf32521420a75c7941838c3cefa75f30b80f5a97, an Apple-trusted installer signature and successful Gatekeeper assessment. Inspect package contents, destinations and scripts before installing. Stop on existing tool collisions, a service-starting install script, an unbounded allocation or insufficient space. Desktop security exceptions and global configuration changes are outside the approval.

After separate guest and service approval, record the pinned guest/kernel/image and the effective resource limits. Run the read-only preflight for **each** backing volume using the total peak budget in bytes. Verify at startup and under ten minutes of load that the physical reserve, CPU/memory limits and swap criteria hold. Use a harmless owned canary and approved test endpoint to observe confinement; verify absence of host paths, control sockets, secrets and external routes. Retain startup and load samples, an independent observer record, a clean restore compared to an external audit checkpoint and both healthy and unresolved recovery cases. Keep evidence signed or separately retained as required by the live contract. Missing evidence leaves live qualification open.

For the approved future load window, run `python -m research.experiments.feasibility.host_samples VOLUME --pid VM_PID` and retain the JSON lines privately. The ten-minute default samples every five seconds; repeat the PID option for explicitly selected processes. A vanished process, unreadable swap metric or disk reserve breach ends collection with an error. The operator must stop the trial if the reserve is threatened. This sampler measures host swap and named-process RSS; verify the guest limits, guest memory and confinement independently. Use `--seconds 0` for a single pre-trial reading.

### Verified installer staging

The M3 on macOS 26.1 accepted the official ARM64-compatible 1.7.1 installer. Its 169,630,704 bytes matched the release SHA-256 above. Apple notarization, Gatekeeper and the Apple Inc. – Containerization installer certificate (UPBK2H6LZM) passed. The archive contained only PackageInfo, Payload and Bom. Its 50 entries target /usr/local, with 477,686 KiB of declared installation space. Only the existing root-owned mode-0755 directories /usr/local and /usr/local/bin overlapped. Their recorded ownership and modes matched. At inspection the projected margin above the 10 GiB reserve exceeded 3 GiB. This budget covers the installer payload only. Administrative authentication is required to install. Verify the package receipt and CLI version after installation before seeking authorization for a pinned guest and stopped-state restore drill.

### 11 December · measured Apple Container trials

Apple Container 1.7.1 (a15b460) passed the installed receipt, codesign and server checks on the M3. The initial Alpine VM cold start took 11.81 s. Its runtime had one CPU, 256 MiB, UID/GID 65534, a read-only root, zero capabilities, no published ports or host mounts, and only loopback. A route lookup failed as expected. The guest exposed a shell to its host administrator, so this capacity probe cannot certify a restricted production runner.

The initial ten-minute capacity sample contained 121 readings. Minimum free space was 11.25 GiB. A separate ten-minute Python checkout probe sent 60 real requests per minute. The first 300 succeeded. The programmed fault returned 503 on the next 300. The concurrent host sampler captured nine minutes of that run with 11.56 GiB minimum free and 75.75 MiB peak RSS across selected host processes. The guest cgroup peaked at 37.10 MiB. Mapped/shared VM memory and all other host processes are outside that RSS total. [Measured windows](../research/experiments/p4/qualification_observations.jsonl) · [Capture metadata](../research/experiments/p4/qualification_capture.json)

A full-duration repeat stopped after 277.60 seconds and 55 host readings when free space fell to 9.81 GiB. The runner removed its project guest. The previous two stopped probes and their downloaded image references were subsequently removed. Host admission **failed** the sustained reserve check. The first run still supplies genuine workload observations. Replaying its bytes through registered ingestion, native detection, candidate ranking and bounded investigation supported the checkout latency observation and abstained on cause. Its action set was empty.

After sufficient space becomes available on the runtime data volume, run the following from the P4 checkout using the project interpreter and a new private output directory. The command preserves measurements and removes its named guest. Guest initialization may need a trusted image download. Stop on the first failed reserve or confinement check.

```sh
python -m research.experiments.p4.qualify_host "$HOME/AEGIS-private/host-qualification/new-trial"
```

The target store accepts only the two registered operations with an unexpired, scope-bound signed grant. The independent probe reads fixed checkout and guard paths. Native tests cover durable receipts, interrupted writes, role rejection, fresh rollback, health timing, signed restore checkpoints and audit failure. A qualified live target still needs a provisioned trust root, an authenticated grant for its displayed envelope, a separately permissioned observer and verified restore/reconciliation. The offline approver cannot issue a guest grant. The measured workload had no remediation endpoint.
