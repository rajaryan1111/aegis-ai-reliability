# Offline incident-loop simulation

Run the following from the offline implementation checkout using the existing AEGIS Python 3.12 environment and PostgreSQL 16 server tools. The sample creates and stops its own temporary socket-only cluster with generated credentials. It requires the native lab's disk reserve. It never connects to the original study lab or a live target.

```sh
python -m research.experiments.p4.demo
python -m research.experiments.p4.demo --unresolved
python -m pytest -q tests/test_offline_loop.py
```

The first scenario supplies five healthy synthetic minutes and one degraded minute, displays the trusted envelope and waits for an explicit choice. An approved proposal changes one Boolean in the fixture database. Three subsequent healthy windows produce a simulated RESOLVED verdict. The second scenario supplies persistent unhealthy observations. The first verdict enters MANUAL and the terminal presents a new restore proposal for separate consent. The rollback restores the prior flag value and receives a fresh observer verdict. A restored flag with unhealthy signals remains MANUAL. Empty input cancels. DECLINE records the decision and leaves the fixture untouched.

The terminal role uses a fresh socket login for the review. The database restricts each of the five identities to scoped procedures. The scenario operator provisions all identities and advances simulated time. This arrangement exercises permission boundaries without establishing independent human approval or independent live measurement. Proposal and audit digests use a restricted canonical JSON domain with ASCII keys, UUID strings, booleans and integers. Admission binds source observations, audience, policy and generation. Audit entries and dispatches commit with their transitions. Sequential minute evidence is explicit; proposals and grants also expire by wall clock. Reconciliation requires target-local durable proof. Ordinary operating roles cannot edit fixture state, grant themselves authority or rewrite history.

The tests cover distinct login permissions, duplicate first approvals and dispatches, changed evidence envelope, expired/revoked grants, stale generation, policy and revision, transactional audit failure, target commit before lost acknowledgement, a native dump and restore before reconciliation, inconclusive proof, healthy and unresolved observations and compensating consent. The accountable human decisions in a real trial, isolation under load, independent observer instrumentation, external audit anchors and production authentication remain outside the simulated evidence. The fixture schema has no network, shell or infrastructure adapter. The production application and P3 REPORTED state have no path to it.

### Enrolled Apple Container trial

The owner provisions an Ed25519 public key in the immutable guest image. The target, read-only observer and relay have distinct Linux IDs. The host administrator controls Apple Container. The relay inside the guest has no runtime socket or database access. Only the fixed guest endpoint processes the registered flag operation and its separately authorized compensation.

Run preparation with the existing project interpreter. Use a fresh private directory for each trial. The recoverable and persistent scenarios require their own measured baselines and signed proposals. Preparation checks all three roles, rejects an unsigned packet, stops the target and verifies a clean restored copy on a separate volume. Keep the original registration, archive and verification evidence outside Git.

```sh
python -m research.experiments.p4.guest_prepare --directory "$trial" \
  --public-key "$public_key" --keygen-apk "$verified_apk" --scenario recoverable
python -m research.experiments.p4.qualify_host "$capacity"
python -m research.experiments.p4.live_approval "$trial" enroll "$capacity"
python -m research.experiments.p4.live_approval "$trial" provision-control "$lab"
python -m research.experiments.p4.live_approval "$trial" propose
```

The proposer observes five healthy minutes and a degraded minute. The proposal displays the incident, target, expected generation, current and requested values, evidence digest and expiry. Inspect that proposal before using the following command in your own terminal. The challenge lasts five minutes. The review takes another fresh minute of measurements before requesting your confirmation and key passphrase.

```sh
python -m research.experiments.p4.live_approval "$trial" review "$proposal" --key "$owner_key"
```

The reviewer confirms the displayed digest. The target verifies the signature and lease using its clock. Its SQLite transaction records the change and receipt together. The observer checks the receipt and measures customer and downstream health. If the terminal closes after dispatch, resume observation with `python -m research.experiments.p4.live_approval "$trial" observe "$proposal"`. A persistent failure can enter manual review. Only a fresh compensation proposal can restore the prior flag. Generate it using `propose --parent "$proposal"`, then review and sign its own digest. A missing or inconclusive observation leaves the action under manual review.


Use the admitted capacity directory for subsequent trials on the same qualified host. Set `lab` to the running socket-only project PostgreSQL lab. Each fresh enrollment has a separate scoped control schema. Consent, keyed dispatch and the two audit rows commit together. The console's `review-current --key "$owner_key"` command displays a fresh grant when an unreviewed grant is near expiry. Only the owner runs this command. Its local digest challenge and signature apply to the displayed grant.

The read-only observer signs each full minute's summary and sample digest. It independently computes a verdict from its own measurement history and the target receipt. Its temporary private identity is scoped to one guest boot. Losing that identity or its history during a trial prevents a positive verdict. After an ambiguous send, preserve the target and journal and reconcile first. The legacy first-dispatch helper `python -m research.experiments.p4.reconcile_evidence "$trial" "$proposal"` can prove an expired, unapplied action against the exact enrolled backup. It retains the original resource lock.
