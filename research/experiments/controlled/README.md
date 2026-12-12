# Controlled release investigation · approved amendment and protocol

Owner authorization on 12 December 2026 from `ae30cca09c4f2a73e6469bb073f1838f3acbecc9` covers roadmap items 01–05 only. This separate milestone is a read-only, local instrumented lab. It grants no remote ingestion, third-party access, publication of traces, hosted change, model promotion, remediation or later phase. Historical proposals and sealed studies remain frozen. [Plan](../../../docs/superpowers/plans/2026-12-12-controlled-release.md)

## Fixed acceptance design before collection

Use two fresh sessions, one instance per condition per session, order shuffled and hidden from the ranker. Within a case send 16 v1 warm-ups, then 16 matched requests in v1/v2/v2/v1 blocks. Maintain at least 25 ms per request start interval. All receive a checkout deployment near the comparison boundary except the absent-marker test. Controller timing and injected conditions are private evaluator data. Log a hash of the plan before executing it. Generate decisions solely from signed, timestamped samples, a fixed expected count and the rollout record. No tuning on acceptance cases. Equipment and generated load are controlled, not production.

| Condition | Intervention after warm-up | Required first decision |
|---|---|---|
| A · regression | v2 checkout adds 80 ms | release candidate, checkout |
| B · coincidence | inventory fails across versions | dependency, inventory. No rollback advice |
| C · delayed | A with inventory spans withheld until after the first cutoff, then delivered in reverse | abstain, then recover A in a separate version. Original must be byte-reproducible |
| D · healthy | normal release | healthy, no diagnosis |
| Downstream | inventory adds 65 ms across versions | dependency, inventory |
| Cascade | same downstream latency with propagated errors | dependency, inventory |
| Single service | gateway adds 60 ms | service, gateway |
| Gradual | inventory grows by 6 ms per request, 6–96 ms | dependency, inventory |
| Missing | B with inventory observations dropped in comparison | abstain |
| Noisy | two isolated 80 ms checkout outliers in otherwise normal load | healthy, no diagnosis |
| Ambiguous | inventory adds 60 ms and v2 checkout independently adds 80 ms | abstain |
| No marker | A without deployment record | abstain |

Detect a service at ≥25 ms median increase or ≥25 percentage point increase in errors over the warm-up. Use the first contributing crossing in the affected comparison as descriptive onset. Compare checkout cohorts, require ≥25 ms v2 contrast or ≥25 point error gap with v1 stable and no shared dependency breach. Avoid single-cause attribution with conflicting independent excess. Require complete matched exposure, valid links, timely observations and release record. Show confidence as evidence conditions only. No probabilistic calibration estimate from two repetitions.

Score first decisions including failures. Positive detection is any condition except healthy and noisy. Eligible localization is A, B, downstream, cascade, single service and gradual. Report correct leads over all eligible cases, inappropriate release leads on all non-A cases, false leads on controls, coverage, abstentions, trace completeness, successful decisions and offline equality. Compare a chart proxy (existing P2 standardized ranking with observed median centers and fixed 15 ms, 0.1 error fraction, 10 request scales) and always blaming a visible last deployment. No human comparison. Report decision time from first abnormal request to detection and wall time to compute an investigation separately. Keep all negatives. Require correct A–D in both sessions, no erroneous deployment accusation, no unsupported control leads, no future leakage, no faults escaping the lab, matched counts or explicit gaps and verified replay. Report every other miss. Never silently retry a failed measured run.

## Admission and evidence

Use a non-root account on the 8 GiB M3. One serial workload, three loopback listeners, SDK local export only. Reserve ≥10 GiB free, cap workload process RSS at 512 MiB, evidence at 32 MiB per run, 64 requests per case, 12 cases and 180 s per session. Abort on limit or sustained memory pressure. Record wall time, process CPU, peak RSS, free disk, storage growth, swap and first healthy signal. No paid services. Never commit runtime evidence, labels, access codes or keys. Owner-only local evidence expires after 30 days. Bind every decision to its cutoff and input digest. Cleanly stop twice and verify offline reconstruction before acceptance.
