# Dataset audit · 2026-12-06

Use RCAEval with the **specific distribution and filename pinned** for offline research. Use controlled, first-party synthetic telemetry for replay and operator-visible demonstrations. The [candidate cards](../dataset-cards/CANDIDATES.md) record access, rights, size, validity and disposition for the alternatives. The [RCAEval card](../dataset-cards/RCAEVAL.md) defines the release boundary and split protocol. The [experiment](../experiments/datasets/README.md) contains the retrieval procedure, checksums, actual runs and limitations.

## Evidence and coverage

The public author index at `8b6c06a7a15bcecdbf70b611a13b789c5925dc17` yielded 735 rows in eight revision-checked viewer pages. We screened those metadata rows, read the schemas of six Parquet files including the index and profiled three corresponding original CSV cases from Zenodo v2, one per suite and one per system. Each measured injection timestamp was also available as an archive sidecar. The sample was selected for coverage and ease of reproduction. It has no statistical sampling guarantee. [Pinned dataset](https://huggingface.co/datasets/phamquiluan/RCAEval/tree/8b6c06a7a15bcecdbf70b611a13b789c5925dc17) · [Zenodo v2](https://zenodo.org/records/14590730) · [Member manifest](../experiments/datasets/manifest.json)

| Index check | Observed result | Consequence |
|---|---|---|
| Cases, identity and timestamp bounds | 375 RE1, 270 RE2, 90 RE3. Zero missing index cells, duplicate IDs, repeated system/onset pairs, out-of-range injections, count mismatches or discrepancies between names and listed service/fault/repetition. | Consistency checks cannot independently validate which component caused an observed symptom. All three sampled gold services occur in their metric headers. |
| Correlation and leakage | 192 repeated dataset/service/fault groups. One overlapping interval pair, `re2ss_orders_disk_1` and `_2`, shares 312 inclusive seconds. Every case path encodes service and fault. Eight cases flag a root-cause sidecar. | Co-group overlaps and repetitions. Isolate sidecars, index, paths and annotations from features, retrieval, prompts and run traces. Detect copied or nearly identical signals before freezing a larger benchmark. |
| Modalities | RE1 has metrics only. Sock Shop has no traces. RE2-TT has logs in 89/90 cases. RE3-SS and RE3-TT each have F1–F4 in this index, despite F5 in the card's summary table. | Record modality availability and the denominator per task. Missing sources warrant a coverage flag. Do not synthesize zero-valued observations. |

[Computed index results](../experiments/datasets/index_results.json) · [Author's known data notes](https://huggingface.co/datasets/phamquiluan/RCAEval/blob/8b6c06a7a15bcecdbf70b611a13b789c5925dc17/README.md)

## Three-case integrity probe

| Case | CSV rows × metrics, excluding clocks | HF index metrics | Missing cells / total | Columns with gaps | Constant / all-zero observed values |
|---|---:|---:|---:|---:|---:|
| RE1-OB adservice CPU 1 | 4,201 × 49 | 49 | 0 / 205,849 (0%) | 0 | 3 / 3 |
| RE2-SS catalogue memory 1 | 1,441 × 443 | 77 | 174 / 638,363 (0.027%) | 9 | 176 / 126 |
| RE3-TT ts-auth-service F1 1 | 1,801 × 1,363 | 315 | 205,776 / 2,454,763 (8.38%) | 276 | 406 / 242 |

Each measured clock is unique, ascending and one second apart. Injection falls on a row. RE1 includes a second identical time column. The three sampled metric files have distinct SHA-256 digests, zero entirely missing columns and zero infinities. Gaps are excluded when classifying observed constants. A valid zero can coexist with missing values. These results do not address duplicate content across unexamined cases, trace completeness, log clock skew or the correctness of the intervention itself. [Per-case results](../experiments/datasets/results.json)

The raw `metrics.csv` files include counters, pod and infrastructure fields. The indexed standardized frames have fewer columns in RE2 and RE3. The archive directories also contain `simple_metrics.csv`. Upstream [file-selection tests](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/tests/test_metric_files.py) show why a default reproduction can consume a different view. The metrics in this probe establish schema divergence between these inputs. Row-level equality with an alternate simplified export remains untested.

## Loader and baseline consequences

`read_metrics` selects Parquet first or constructs a union of timestamps from nonempty JSON series and leaves gaps. The CSV `read_data` path drops `time.1`, converts infinities to missing, forward-fills, then zero-fills remaining gaps. It also removes latency-50 and relabels latency-90. Depending on options, preprocessing can drop constants and low-variation columns. BARO can intersect independently filtered pre/post feature sets, so a channel constant before a fault can vanish. Record per-column transform decisions, unit conversions and missing masks. Reject conflicting duplicate clocks and targets that disappear during normalization. [Readers](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/RCAEval/utility/__init__.py) · [Preprocessing](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/RCAEval/io/time_series.py) · [BARO](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/RCAEval/e2e/baro.py)

The three temporal Isolation Forest probes ranged from 0.452 to 0.957 proxy average precision. On the Train Ticket case the calibrated detector flagged 157 of 225 pre-injection evaluation rows. The independent shift ranker placed the gold prefix first, first and third using known injection time. This is an engineering smoke test. Promotion requires incident-level splits, blind diagnosis, causal feature construction, independent negatives, operational thresholds, and uncertainty estimates. [Protocol and counts](../experiments/datasets/README.md)

The pinned upstream BARO implementation ranked the gold service 1/13, 2/17 and 16/73 on these same three cases with oracle onset. RE2 and RE3 used wide CSVs in place of the default simplified views. [Method, inputs and interpretation](../experiments/datasets/README.md#published-baro-implementation--2026-12-07) · [Observed ranks and digests](../experiments/datasets/baro_results.json)
