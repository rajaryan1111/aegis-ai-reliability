# Controlled release investigation · measured results

12 December 2026 · [design](README.md) frozen at `8a40920` · software frozen at `8a9d6db` · [local walkthrough](../../../docs/CONTROLLED_RELEASE.md)

The comparator isolated the checkout regression in both sessions, rejected the misleading deployment in both and abstained at both incomplete cutoffs. This is a small engineering acceptance test on one owned application with designed faults. It does not measure production effectiveness, human task completion, incident prevalence, generalization or savings.

## Collection and decisions

Two separate Python processes ran randomized 12-case sequences on the 8 GiB Apple M3. The second used a fresh locked environment. The release script used CPython 3.12.16 with the live group and no model, PostgreSQL or external collector. Across both sessions 768 gateway requests yielded 768 unique within-session trace IDs and 2,304 server spans by SDK counts. Each request traversed three actual HTTP services. Missing and delayed exporter conditions operated after SDK capture.

| First-cut measure | Observed | Interpretation |
|---|---:|---|
| End-to-end cases completed | 24/24 | All workload contexts closed, all planned cases included |
| Detection | 20/20 positive, 4/4 negative | 24/24 correct, including gradual, noisy and missing-data cases |
| Correct service lead on eligible cases | 12/12 | Only the six single-source conditions per session |
| P2 rank top service | 3/12 | Same eligible cases, fixed-scale median chart proxy. It can rank upstream symptoms first |
| Latest visible deployment as source | 2/12 | Guessing checkout on the same eligible cases |
| Incorrect release leads | 0/22 | Non-A first cuts. Latest-visible-change heuristic would name checkout on 20/22, including cases where attribution must be withheld |
| False diagnostic releases on controls | 0/4 | Healthy and noisy |
| Abstention | 8/24 | Both repeats of delayed, missing, ambiguous and absent rollout record. All eight required abstentions observed |
| First-cut signal completeness | 2,240/2,304 (97.22%) | 32 intentionally delayed and 32 deliberately dropped. No unexplained loss. After late arrivals 2,272/2,304 (98.61%) |
| Historical reconstruction | 26/26 | 24 first decisions plus two later versions verified against signed receipts in fresh processes |

| Condition | Each first decision, two of two | Diagnostic evidence |
|---|---|---|
| A · release | Checkout v2 | Session 1 medians were 0.58 ms v1 and 85.18 ms v2. Session 2 measured 0.81 and 87.28 ms. Checkout had no errors. Overall inventory medians stayed below 0.2 ms |
| B · coincidence | Inventory | Both versions failed 8/8 each and inventory failed 16/16 per session. Checkout medians were 1.64/1.40 ms and 1.26/1.39 ms. No release lead |
| C · delayed | Abstain | Only 80/96 spans present. Later 16 older events arrived in reverse order in each run. Version 2 reached 96/96 and led with checkout. Both earlier versions remained unchanged |
| D · healthy | No incident | Checkout medians of 0.96/1.07 ms and 0.41/0.48 ms. No errors or hypotheses released |
| Downstream, cascade, gradual | Inventory | Shared slowdown, propagated failures and rising duration were visible in child spans |
| Single service | Gateway | Local duration increased beyond child time |
| Missing, ambiguous, absent marker | Abstain | Cannot exclude a missing dependency, separate simultaneous faults or establish rollout time |
| Noisy | No incident | Two isolated outliers did not shift the service median enough to trigger |

The thresholds and evidence rules were fixed in advance. These cases were deliberately designed and repeated on one clock. The 24 outcomes are dependent, so no independent population interval or calibrated probability is asserted. Neither the predeclared chart proxy nor the last-change guess measures a responder. A disagreement between the latest-release heuristic and a required abstention counts as unsupported attribution even when the hidden fault involved a release. There were no failed measured cases or retries. Development failures included a missing-metrics completion check, future metadata in a manually recut snapshot and a revision-specific dependency effect hidden by its aggregate median. Regression tests cover all three.

## Latency and resource evidence

| Scope | Session 1 | Session 2 |
|---|---:|---:|
| First healthy warm-up signal after runner budget start | 16.93 ms | 15.55 ms |
| Workload wall time | 17.410 s | 17.535 s |
| Process CPU time / one-core average | 1.402 s / 8.05% | 1.890 s / 10.78% |
| Process peak resident bytes | 32,899,072 | 41,041,920 |
| Run directory growth, logical bytes | 311,624 | 311,741 |
| System swap before → after (MiB) | 4,290.12 → 4,282.12 | 4,282.12 → 4,282.12 |
| Free disk at end | 86.07 GiB | 86.06 GiB |

The wall and CPU intervals cover admission, services, workload, collection, partition verification and first decisions through the receipt boundary. They exclude initial imports, later offline replay, browser, environment installation, grading and CI. Peak is the Python process high-water RSS including threads. Storage includes plan, scored results, signed receipt and partitions. Each run also has a separate 32-byte key. No dedicated host or idle-machine claim. No incremental paid APIs, billing activation, models or hosting. Additional service spend ₹0.

- First qualifying request to completed first diagnosis, 20 detected windows, median 945.65 ms, nearest-rank p95 1,783.68 ms, maximum 1,807.74 ms. The onset source is rounded to millisecond precision. The delay includes waiting for the comparison window and publication.
- In-process comparison only over 24 first decisions, median 1.859 ms, nearest-rank p95 2.353 ms, maximum 3.328 ms. This is not human investigation time. The viewer polls every two seconds during collection.

## Integrity and review

Receipt SHA-256, in session order, for authorized local verification only. Raw packets, labels and signing material remain outside Git.

```text
4a01aadd95cf14a8ece30ba647bc08dc33fc545cccd82528f9b2c6c753f680b6
b6533305d854277f28207583ffaed250b2d8e8ef3f7cd077099c62944f0bab6d
```

Separate offline checks verified private modes, unique identities, every arrival through its cutoff and exact prefix equality for both late batches. The first-cut tuple remained intact and each late event occurred before that cut but arrived later. This is same-author, same-device verification. No external custody or human evaluation.

The acceptance browser exercise used installed Chrome and Playwright. The authenticated capture exposed all 13 decisions and five outcomes, including linked evidence and an export without the access grant. The runner covered denied access, retry after failure, keyboard selection, both themes and narrow widths. The sampled controls had minimum border contrast of 3.70 and 4.51, no missing labels or horizontal overflow and visible focus. A separate A–D smoke session observed the live-to-recorded transition and all five versions. It is excluded from the performance denominators. There was no screen-reader user study or hosted release.

## Assessment against the original rubrics

Keep every [engineering score](../../../docs/strategy/README.md#technical-assessment) unchanged, including 8.9 overall, 7.6 AI effectiveness and 7.4 production readiness. The local workflow removes a demonstration gap. It does not establish autonomous capability, external accuracy, independent review or production readiness.

| Product dimension | Prior → current | Capability + evidence + user fit + rollout | Basis |
|---|---|---|---|
| Real-world usefulness | 3 → 6 | 2+2+1+1 | A complete repeatable owned investigation with counterevidence and a concrete check |
| User-friendliness | 6 → 6 | 2+2+1+1 | Keyboard, small-screen and error recovery checks. No independent user observation |
| Integration readiness | 3 → 5 | 1+2+1+1 | Actual bounded SDK intake, scoped replay and failure handling. No external connector lifecycle |
| Enterprise adoption | 2 → 2 | 1+1+0+0 | No pilot |
| Business value | 2 → 2 | 1+0+1+0 | No time or financial study |
| Competitive differentiation | 4 → 6 | 2+2+1+1 | Tested delayed contrast against simpler proxies on this task only |
| Developer experience | 6 → 6 | 2+2+1+1 | Repeatable startup, verification and shutdown. No independent onboarding |
| Demonstration quality | 6 → 6 | 2+2+1+1 | Stronger demo content within the same internal evidence tier |
| Maintainability | 6 → 6 | 2+2+1+1 | Reviewed contracts and tests. No second maintainer |
| Scalability | 3 → 3 | 1+2+0+0 | Single-process, short bounded workloads only |

These are engineering judgments using the original whole-point adoption lens. No new composite or diagnostic rating is introduced. The next proposed step is a separately approved blinded responder comparison against a chart and change checklist. Stop here.
