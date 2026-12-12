# Technical handover

[Decision brief](README.md) · Baseline PR 12 · 12 December 2026

## Explain it in one minute

AEGIS validates an authorized observation snapshot, detects a symptom and ranks services to inspect. In a private workflow an investigator can gather supporting evidence and decline to make a claim. A separate human, policy and restricted runner govern a controlled effect. An observer checks what actually happened. The hosted demonstration exercises only detection and ranking on fixed synthetic inputs. The most important engineering decision is keeping diagnostic evidence, permission to act and proof of recovery separate.

## Code map and boundaries

| Question | Start here | What to check |
|---|---|---|
| Where do inputs enter? | [API](../../aegis/api.py), [ingestion](../../aegis/ingestion.py), [store](../../aegis/store.py) | Registered bytes, immutable content, authenticated scope, audit and idempotence |
| What does the signal mean? | [Detection](../../aegis/detection.py), [protected backend](../../research/experiments/p5/ui/api/replay.py) | Causal windows use events available at the cutoff. The hosted limit is 200 ms. Rank is largest absolute standardized deviation. A historical crossing can remain after current recovery |
| What can the investigator do? | [Investigation](../../aegis/investigation.py), [worker](../../aegis/offline_graph.py), [read tools](../../aegis/read_tools.py), [verification](../../aegis/verification.py) | Bounded reads, candidate scope and evidence verification. No model execution authority |
| Where is recovery tested? | [P4](../../research/experiments/p4), [approval tests](../../tests/test_live_approval.py), [receipt recovery](../../tests/test_offline_loop.py) | Exact approval, distinct identities, effect receipts and observation in approved fixtures. Check target and generation before dispatch |
| How are claims evaluated? | [Evaluation plan](../EVALUATION_PLAN.md), [P6 decision](../P6_PRIVATE_MVP_PROPOSAL.md), [P7 studies](../P7_ADVANCED.md), [traceability](../REQUIREMENTS_TRACEABILITY.md) | Separate test labels from ranking. A synthetic engineering gate cannot authorize a real deployment |
| What is online? | [Deployment guide](../PROTECTED_REPLAY.md), [UI](../../research/experiments/p5/ui), [CI](../../.github/workflows/foundation.yml) | Protected seven-file bundle. No local credentials, model runtime, registered case store or effects |

### Private startup from an authorized clean copy

Use a short checkout path on a non-root account with Python 3.12, uv and PostgreSQL 16 server utilities on PATH. Reserve 10 GiB free. Keep local state outside synchronization services. Do not initialize over an existing lab, backup directory or the original restricted checkout. See [native setup](../LOCAL_FOUNDATION.md).

```sh
uv sync --locked --python 3.12
uv run --no-sync python -m pytest -q tests/test_preview.py tests/test_shift.py
uv run --no-sync python -m aegis.lab init
AEGIS_API_CONFIG="$PWD/.aegis/api.json" uv run --no-sync uvicorn aegis.api:create_app --factory --host 127.0.0.1 --no-proxy-headers --no-access-log
```

From another terminal in the same checkout run `uv run --no-sync python scripts/smoke.py`. It imports the registered fixture and checks replay. Stop HTTP with Ctrl-C and run `uv run --no-sync python -m aegis.lab stop`. On subsequent sessions use `uv run --no-sync python -m aegis.lab start` before launching the API. If the socket path is too long or shared memory is denied, preserve the current lab and move testing to an authorized environment. Never broaden access or log a credential to get past a setup error.

For the private operator walkthrough, follow the [P5 instructions](../../research/experiments/p5/README.md) with `uv run --no-sync python -m research.experiments.p5.operator`. Use the printed loopback location. Keep viewer and approver separate. The private operator experience is distinct from hosted replay. The approved simulations are the only contexts in which to demonstrate an effect. A human grant must match the reviewed proposal. A receipt is a record of an effect, and an independently scoped observation is needed to judge recovery. On an ambiguous acknowledgement, reconcile the receipt before retry. Never interpret a failed observer as success.

### Verification and deployment

- Run the locked PostgreSQL and software suites as listed in [CI](../../.github/workflows/foundation.yml). Graph comparison uses a disposable environment and the pre-discovery guard. The model profile is separate. Avoid installing heavyweight extras for the replay.
- The [browser lab](../../research/experiments/resilience/browser_lab.py) targets loopback only. Lighthouse and local load results are controlled laboratory evidence. Seven prior optional skips are not proof that those paths ran.
- Only the approved deployment-specific URL should be opened by authorized viewers. Never share access tokens or upload the repository root. Existing Vercel authentication protects deployment URLs and a separate firewall deny rule protects the production alias. Verify both after an actual release. Keep the last good deployment and use the [rollback procedure](../PROTECTED_REPLAY.md). This stabilization changed no hosted path and requires no deployment.
- If readiness fails but liveness succeeds, inspect canary, capacity and correlation ID. A rate limit requires waiting. Keep no-store responses and the bounded synthetic cache. Never add customer data to that cache.

### Security decision

The locked graph comparison pulls orjson 3.13.0 through langgraph-sdk and langsmith. Removing it from that dependency environment without changing those requirements would invalidate the declared comparison. The default worker and deployed replay do not require it. The full graph audit reported no fixed versions for the four advisories on 12 December 2026.

| Advisory | Risk in affected code |
|---|---|
| [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403) | Decoded key substitution through collisions |
| [PYSEC-2026-4404](https://osv.dev/vulnerability/PYSEC-2026-4404) | Serializer memory corruption when writing strings and numbers |
| [PYSEC-2026-4405](https://osv.dev/vulnerability/PYSEC-2026-4405) | Decoder use-after-free involving a released memory view |
| [PYSEC-2026-4406](https://osv.dev/vulnerability/PYSEC-2026-4406) | Serializer memory corruption when closing nested arrays |

The [audit check](../../scripts/check_graph_audit.py) restricts the exception to the existing set and version. The [runner](../../scripts/run_graph_test.py) blocks package and native loads and dumps before pytest imports and detects swallowed calls. Keep the profile isolated with owned inputs only. This tests the reachable path and leaves the vulnerable package installed in the disposable environment. It cannot protect arbitrary processes or unreviewed imports. Once a compatible patch is identified, refresh the lock in a review branch, require a clean audit, rerun graph restart and isolation tests, then review removal of the exception. Do not replace the package with an untested shim.

### Evidence and restore

Retain the private primary and secondary directories and owner-only checkpoints. Paths are recorded in the owner report. Check the expected manifest hash against a separately retained trusted pin before extracting into a **new** private directory. The manifest verifies archive and per-file SHA-256. It does not protect against a person who can replace both evidence and every trusted pin.

```sh
uv run --no-sync python -m research.experiments.hardening.archive restore "$ARCHIVE" "$NEW_DIRECTORY" "$MANIFEST_SHA256"
```

Use [worklog pins](../WORKLOG.md) for the selected archive. The prior backup contains nested archives for the quality and diagnostic studies. Restore that outer layer and then each inner archive against its own pin. Arrival and offset use direct sibling archives. Compare restored inventories before use. Preserve originals and failed runs. Never restore over active state. Use a separate, encrypted owner-controlled device with independent key custody when authorized. A new directory on this Mac is not an independent backup.

For application data, restore roles, database and partitions into an isolated target. Verify source hashes, tenant denial, job replay, signed audit continuity and observer state before routing anything to it. Review the [recovery drill](../../tests/test_disaster_restore.py). This same-cluster test does not cover total host loss or the live production environment.

### Research reproduction

Use the [arrival replication guide](../../research/experiments/resilience/REPLICATION.md) for a clean, site-disabled reproduction and separate scorer. For this task's correction, use the [frozen protocol](../../research/experiments/stabilization/README.md) and the preserved decisions. A permitted independent evaluator may reproduce from the frozen commit using CPython 3.12.4 and `python -m research.experiments.stabilization.trial NEW_PRIVATE_DIRECTORY` in a clean checkout, with output outside it. Match the receipt and report against the worklog pins. Do not regenerate a held-out set for tuning. Source, settings and seals permit comparison, while the learning and grading steps still share the same author and process.

Older studies remain valid for their stated cohorts. P6 model arms abstained in all eight cases. P7 did not show the proposed temporal or graph challengers beating their controls. The arrival study improved delayed evidence but failed under shift. The new correction reduced that failure and still missed one threshold. The responsible conclusion is to keep the deterministic operational settings and evaluate future changes on new authorized material.
