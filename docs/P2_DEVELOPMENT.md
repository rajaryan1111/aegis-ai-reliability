# P2 offline development protocol

Freeze before fitting. This is a synthetic development comparison. No final test or field-impact claim is eligible. Exclude every external RCAEval case and the explored P1 fixture from the model study. Use the latter only for an independent deterministic smoke test.

Generate two synthetic systems, six opaque service slots each, with one case per (system, affected slot, metric family). Schedule the 18 disjoint groups per system in seeded shuffled order (seed 17), 20 minutes apart. Use a five-minute normal prefix, one-minute injected shift, and two minutes of subsequent observations at 15 s intervals. For each system allocate 10 early groups to fitting, 4 to validation and 4 to a development check. Each case has disjoint raw samples and deterministic noise. Keep truth external to feature matrices. Archive IDs and plan digest with reports. Measure simulated availability with a one-second lag. An unknown arrival time disqualifies an observation for online-style scoring.

Compare 60 s trailing windows of latency, error ratio and request count at 15 s stride. Freeze robust median and MAD scaling on complete normal training windows. A training-derived center and scale may be applied to other partitions. Rank services by maximum channel deviation. Compare the detector against sklearn Isolation Forest and a small CPU PyTorch autoencoder. Use the fixed model grids in MODEL_PLAN. Pick thresholds and hyperparameters on validation only under ≤1 false alarm per observed normal service-hour. Count consecutive flags as one event. Retain failure counts and latency. Compare frequency and service-identity controls on all six candidates. Record performance per system and parameter seed. Treat all synthetic splits as development, and require a new untouched protocol for confirmation.

## Frozen scoring details

A decision at 15-second boundaries uses the preceding 60 seconds and only rows already available. Shift-period truth is the affected service at cuts strictly after 300 s through 360 s inclusive. Four adjacent positive flags can cover one true event. Count a predicted interval once, match each overlapping true event at most once, and count unmatched intervals as false alarms. A pre-onset alert overlapping the injection receives delay to its first in-event flag. Use the most conservative threshold attaining maximum validation event recall under the alarm budget, then fewer false alarms. Compare a fixed robust channel-deviation threshold, the forest grid and reconstruction error. Rank all candidates at 360 s as a fixed oracle-cut localization task. The label-free ranker receives the window and scale parameters only. Measure the frequency prior and a separate identity-only logistic control trained on candidate indicators. Re-run neural and forest configurations with seeds 17, 29 and 43, limit CPU threads and record every configuration. No test-cohort access or promotion.

## Measured development results · 7 December 2026

Protocol checkpoint `4e72cae`. The [complete record](../research/experiments/p2/development.json) contains all 38 configurations, scaling parameters, split and feature digests, thresholds, validation traces, delays and per-run timings. Each system contributes four development incidents and 2.833 normal service-hours. Rows below use the validation-selected configuration in seed order 17, 29, 43. Grid order breaks configuration ties. Threshold search maximizes recall, minimizes false alarms, then maximizes the threshold. A zero prediction count gives undefined precision. A null delay denotes a miss.

| System | Detector | Events hit out of 4 | False alarms | Average precision |
|---|---|---|---|---|
| alpha | Robust deviation | 4 | 0 | 0.696 |
| alpha | Isolation Forest | 0 / 1 / 0 | 2 / 2 / 2 | 0.130 / 0.171 / 0.113 |
| alpha | Autoencoder | 4 / 2 / 1 | 0 / 0 / 0 | 0.698 / 0.705 / 0.699 |
| beta | Robust deviation | 4 | 0 | 0.731 |
| beta | Isolation Forest | 0 / 0 / 0 | 3 / 2 / 1 | 0.107 / 0.135 / 0.110 |
| beta | Autoencoder | 4 / 4 / 4 | 0 / 0 / 0 | 0.657 / 0.727 / 0.708 |

Robust delays were 45–60 seconds. The beta forest at seed 17 exceeded the development budget at 1.059 false alarms per normal service-hour. Keep that failure. All windows were complete, so the reconstruction loss reduces to the mean over three observed channels. No evidence here covers missing-channel training. The fixed 360-second oracle cut ranked the affected service first in 4/4 cases per system by deviation, versus 0/4 for both prior and identity. Candidate IDs break ties in ascending order. These conspicuous single-channel shifts make localization easy. No approach is promoted.

The first timing wrapper reported 45.14 s wall time but failed to query the host clock for memory statistics. An instrumented replay matched every original non-timing field, including all 38 score records. It took 5.1456 s excluding imports and peaked at 347,963,392 bytes process RSS on the M3. Individual run timings include scoring and threshold selection, exclude shared preprocessing and omit the robust score calculation. Host-wide swap change and aggregate memory were unavailable. Paid spend was zero.

To reproduce from the repository root with Python 3.12, run sequentially with the offline disk and memory limits in [the budget](COST_AND_RESOURCE_BUDGET.md).

```sh
uv sync --locked --extra models
uv run --no-sync python -m pytest -q model_tests
uv run --no-sync python -m aegis.benchmark > /tmp/aegis-development.json
```

The core suite reconstructs the manifest and features independently and checks the archived selection without training. The optional model suite exercises scoring semantics. Compare metrics separately from machine-dependent costs. The visible synthetic assignment is development evidence only. T05 still needs a separate sealed replay with renamed services.

## T05 sealed software acceptance protocol

Use two new synthetic inventories, gamma and delta, with six slots each. Create six cases per inventory, one per target, in a seeded shuffle using Python Random(43) for both shuffles and the per-case 64-bit noise seeds in generation order. Assign the channel by target index modulo three. Use the existing 32-tick generator with the 43 ms nominal latency profile for both inventories. Start on 1 February 2026 UTC and advance 20 minutes per case. The inventories share a generator and fault templates. Treat all twelve as synthetic software checks.

Ingest each generated artifact under an opaque ordinal, seal the target in PostgreSQL using the evaluator identity, and give the reader only scoped observations. Freeze all predictions before evaluator reads. Compare all six candidates at the 360 s oracle cut by maximum absolute deviation from the first 60 s window using the fixture scales, then rename slots by a cyclic shift of one and map predictions back. Include pooled frequency and one-hot logistic controls fitted only on the original 20 alpha/beta training assignments, lexical tie order and a seeded random order. Report per-system ranks, AC@1/3/5, Avg@5 and MRR, along with one signal explanation. Keep unscorable cases in the denominator. A balanced target inventory limits identity-based accuracy by construction. This gate tests isolation, reproducibility and rank behavior. Independent scientific confirmation requires a separate frozen population.

## Measured T05 acceptance · 7 December 2026

Protocol frozen in `79be00f`. The [sealed replay report](../research/experiments/p2/sealed.json) records all 12 prediction sets, their joint SHA-256 before grading, observation hashes, signal explanations, ranks and metrics. Each arm ranked all six services in every case. Each system had six cases. The local operator harness holds both identities, uses separate restricted database sessions, serializes all predictions before reading labels and passes only window projections and fitted controls into the ranker. This tests the application boundary in one trusted process. A blinded human study and process-level credential isolation require separate work.

| Arm | Gamma AC@1 | Gamma MRR | Delta AC@1 | Delta MRR |
|---|---|---|---|---|
| Maximum deviation | 6/6 | 1.000 | 6/6 | 1.000 |
| Renamed deviation | 6/6 | 1.000 | 6/6 | 1.000 |
| Prior, identity and lexical, each | 1/6 | 0.408 | 1/6 | 0.408 |
| Random | 1/6 | 0.417 | 2/6 | 0.519 |

For the first gamma case, svc-5 averaged 114 requests at the 360 s diagnosis cut against a 65-request reference. A scale of one request gives a deviation of 49. The full command `uv run --no-sync python -m aegis.sealed` requires the models extra and native PostgreSQL. It ran for 2.78 s wall time with 178,864,128 bytes maximum process RSS and zero reported swaps on the M3. The figure excludes aggregate database memory. Reproduce only for a changed implementation or investigation.

## Reproducing development features across hosts

Linux CI generated a different alpha binary64 digest at the original 36-case reconstruction check. The original host reproduced both archived digests. Gaussian draws depend on platform math. To make model inputs exact, [the original synthetic values](../research/experiments/p2/synthetic-values.json) are pinned by digest and seed in tick, service, channel order. The loader checks all 20,736 regenerated samples against the archive with relative tolerance 1e-14 and absolute tolerance 1e-16, then rebuilds the windows from the archived values. Both original feature hashes must match exactly. A deliberate 0.000001 change fails before scoring.

The P2 report pins the [archived development dependency lock](../research/experiments/p2/development.uv.lock). Its bytes match the lock used for the measured P2 run. The active project lock acquired an optional graph extra during P3. A new benchmark invocation records its actual active lock hash.

The selector now tries the next finite binary64 value below the minimum score when one exists. The strict comparison uses binary64 for the threshold, including when the detector returns float32. On the four-tick tied-score regression both dtypes hit 1/1 events with zero false alarms. The same admission budget and tie-break apply. In each frozen validation split the all-positive rule would exceed the cap with 20 false alarms in 2.833 normal service-hours. The archived fits and selections still stand. [Audit](PROGRESS_AUDIT.md)
