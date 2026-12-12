# When a slow service is waiting

[Protocol](PROTOCOL.md) · [Run or verify](README.md) · [Earlier failures](../replication/RESULTS.md)

In the prior 150-case study a correct first rank did not imply a safe
recommendation. Ten weak changes were missed and ten common waits produced
misleading leads. This follow-up asks if measuring waits helps. Protocol
98ea93b preceded acquisition. Four development and four validation cases
preceded freeze 66f1e2e. A separate inference process received only admitted
observations. No change to operational ranking or approval policy.

## One sealed cut per case

1,760 loopback HTTP orders produced 7,744 spans. Each method saw the same
observations. Pairs below count correct first decisions including controls
and required holds. Each family had two cases per graph.

| Family | Prior rule / 10 | With wait check / 10 |
|---|---:|---:|
| Weak local delay | 3 | 8 |
| Contention | 0 | 10 |
| Wait hidden during contention | 0 | 10 |
| Isolated rollout | 10 | 10 |
| Dependency | 10 | 10 |
| Coincidental deployment | 10 | 10 |
| Noisy control | 10 | 10 |
| Healthy | 10 | 10 |
| Offset | 10 | 10 |
| Dual | 10 | 10 |
| Missing | 10 | 10 |

| Graph | Prior rule / 22 | With wait check / 22 |
|---|---:|---:|
| Chain | 16 | 22 |
| Fan | 17 | 22 |
| Diamond | 16 | 22 |
| Parallel | 16 | 22 |
| Queue | 18 | 20 |

Both remaining misses were weak changes on the queue. Work waiting
behind slow processing crossed the contention threshold (25.602 and
27.855 ms). Withholding was wrong in both cases. The design cannot
reliably separate a downstream queue from the original bottleneck.

| Measure | Previous | Experimental | Descriptive Wilson 95% for experiment |
|---|---:|---:|---:|
| Correct first decision | 83/110 | 108/110 | 93.6–99.5% |
| Detection precision | 83/83 | 90/90 | 95.9–100% |
| Detection recall | 83/90 | 90/90 | 95.9–100% |
| Eligible correct lead and coverage | 43/50 | 48/50 | 86.5–98.9% |
| Lead coverage over all disturbances | 63/90 | 48/90 | 43.1–63.3% |
| Incorrect among issued | 20/63 | 0/48 | 0–7.4% |
| Required hold | 20/40 | 40/40 | 91.2–100% |
| Incorrect hold | 0/50 | 2/50 | 1.1–13.5% |
| Release precision and isolated recall | 20/20 | 20/20 | 83.9–100% |
| Release recall including obscured penalties | 20/30 | 20/30 | 48.8–80.8% |
| False deployment attribution | 0/80 | 0/80 | 0–4.6% |
| Both dual causes active | 10/10 | 10/10 | 72.2–100% |

P2 placed the eligible target first in 7/50 and in the top two in 22/50.
Temporal order scored 0/50 and 20/50. Subtraction and interval union each
scored 50/50 at both depths. Ranking alone does not measure detection.
Ten cases had offsets. The existing completeness flag passed 100/110.
Dual cases still require review. No new release attribution rule.

All preregistered point gates passed. The risk interval extends above 5%.
Cases share one host, application and imposed interventions. Missing wait
instrumentation was paired with contention. This does not estimate the
cost of losing instrumentation on otherwise attributable incidents.
The two descriptive tiers had 0/31 and 0/17 errors, insufficient for
fitting probabilities or establishing discrimination. A strong-only policy
covers 31/90 disturbances, both tiers cover 48/90. No probability curve,
Brier score or calibration claim. Keep this experiment offline.

## Operational record

The sealed run took 43.875 s. Median switch to answer was 339.45 ms before
signing, including collection, and median computation with communication
was 1.308 ms. Sampled process tree peaked at 54.3 MiB RSS and 3.08 CPU
seconds. System pressure reported 35–40% free with stable swap. All 118
paired cuts across three splits reproduced from signed local records.

The separate ten-minute P4 exercise used an ephemeral test identity and
real loopback checkout and guard reads. Five healthy minutes preceded two
60/60 checkout failure windows. One dispatch advanced generation 1 to 2.
Post-action windows had zero errors and p95 of 41, 39 and 40 ms. All 600
guard reads succeeded. A second evaluation agreed with RESOLVED. Reopening
verified approval, file digests and nine journal events. This is a fixture
under one account. Its signature has no live authority.

Offline review of earlier enrolled trials checked the observer signatures,
enrollment binding, local journal hash and verdicts. The 10-event trial
resolved after three healthy windows. The 19-event persistent trial and
separately approved compensation each saw four windows of 60 failures and
stayed MANUAL. A deliberately wrong journal digest was rejected. The
checkpoint came from local custody. No new guest action, independent
custodian, owner re-signature or fresh human validation is claimed.
