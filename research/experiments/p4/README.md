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
