# RCAEval feasibility run · 2026-12-06

**Purpose** · Validate real-case loading, schema variation and repeatable CPU baselines using installed packages. The original probe uses AEGIS code. A separate reproduction runs the pinned upstream BARO implementation. The selected cases cover one system per suite. They are development examples. Their results cannot estimate held-out performance.

**Provenance** · Luan Pham, [RCAEval v2](https://zenodo.org/records/14590730), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Pham, Zhang, Ha, Salim and Zhang, [WWW Companion 2025](https://doi.org/10.1145/3701716.3715290). AEGIS extracted selected members and computed profiles and diagnostic summaries. The separate [author-hosted index and Parquet copy](https://huggingface.co/datasets/phamquiluan/RCAEval/tree/8b6c06a7a15bcecdbf70b611a13b789c5925dc17) declares MIT. The [manifest](manifest.json) lists retrieval paths, byte counts and SHA-256. Keep it outside model inputs because the path and service fields reveal the answers.

## Reproduction

Run from this directory with an interpreter providing the recorded packages. The observed environment was CPython 3.13.5, NumPy 2.1.3, pandas 2.2.3 and scikit-learn 1.6.1 on macOS ARM64. Network retrieval requires `curl` with HTTP range support. Use a new temporary directory outside the Git checkout.

```sh
sample_dir=$(mktemp -d)
python3 fetch_sample.py "$sample_dir"
python3 profile.py "$sample_dir" > "$sample_dir/results.json"
diff -u results.json "$sample_dir/results.json"
python3 index_profile.py > "$sample_dir/index_results.json"
diff -u index_results.json "$sample_dir/index_results.json"
```

The range reader fetches only the central directory and the selected data and time members, with a 9 MB successful-payload ceiling per ZIP. Downloaded members total 2,812,120 compressed and 30,934,377 extracted bytes. Python ZIP decoding verifies CRC, then SHA-256 and exact length are checked against the original run. No full archive checksum was computed. The index script rejects a changed Hub revision. A compatible reader can instead use `python3 index_profile.py --parquet /path/to/cases.parquet` with the manifest-pinned file. The original acquisition used eight `curl` requests to the same viewer rows endpoint, with `config=cases`, `split=train`, offsets 0 to 700 by 100, `length=100`, checking each `x-revision` header. The committed scripts reproduce the analysis without persisting the index or source telemetry here.

The initial Parquet sample, card and metadata files total 4,484,445 bytes. PyArrow 19.0.0 read schema and row-count footers, then `read_table` failed on all six Parquet files with `Repetition level histogram size mismatch`. This matches [Arrow issue 45283](https://github.com/apache/arrow/issues/45283). Upstream reports a fix in 19.0.1. Local verification used the corresponding Zenodo CSV members. The sampled Train Ticket log footer had 40,521 rows with timestamp, container and message, and its trace footer had 88,159 rows with service, trace/span/parent identifiers, operation, times, duration and status. No log or trace values were scored. [Index report](index_results.json) · [Integrity analysis](../../verification/DATASET_AUDIT.md)

## Actual diagnostic results

The Isolation Forest fits per incident on the first half of pre-injection rows, using only varying numeric features with fit-period medians for missing cells. The next quarter calibrates a strict 99th-percentile threshold. Evaluation pairs the last pre-injection quarter with an equally long span from injection onward. The 64 trees use at most 256 samples each, one worker and seed 17. Average precision treats every post-onset row as positive, with a 0.5 positive fraction by construction. Onset is supplied, row labels are proxies, adjacent timestamps are correlated, and trending counters can reveal elapsed time. No independent test incident or parameter search was used.

| Input | Fit / calibration | Evaluation per side | Pre-onset alerts | Post-onset alerts | Proxy AP | Gold service rank / rankable prefixes |
|---|---:|---:|---:|---:|---:|---:|
| RE1-OB CPU | 1,050 / 525 | 525 | 14 | 8 | 0.675941 | 1 / 13 |
| RE2-SS memory | 360 / 180 | 180 | 3 | 121 | 0.956732 | 1 / 22 |
| RE3-TT F1 | 450 / 225 | 225 | 157 | 180 | 0.451827 | 3 / 73 |

The separate descriptive ranker orders prefixes by their largest absolute median shift divided by training IQR. It excludes zero-IQR channels, uses a lexical tie break, and receives the known onset interval. Prefixes can include infrastructure, and one RE1 prefix had no eligible feature. This method differs from BARO's maximum signed transformed point score. The high Train Ticket false-alarm count and severe schema variation rule out treating these thresholds as deployable. [Per-case aggregates](results.json) · [Analysis code](profile.py) · [Split gate](../../dataset-cards/RCAEVAL.md)

## Published BARO implementation · 2026-12-07

We executed the unmodified RCAEval `baro()` function and its `time_series.py` preprocessing dependency from commit `3c3e25f3f50a511beb777117b63ead4acb8fdf5a` on the same three archived CSVs. The driver checks both source SHA-256 values before importing them, plus the original sample digests before each call. The implementation is MIT © 2024 Luan Pham. The study used existing local source and data files. [BARO paper, FSE 2024](https://doi.org/10.1145/3660805) · [Pinned implementation](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/RCAEval/e2e/baro.py) · [Method license](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/LICENSES/LICENSE-BARO)

The default metric-only window uses 600 one-second rows before injection and 600 beginning at injection, with no simulated detection delay or optional feature selection. The driver mirrors the harness's CSV cleanup, including forward fill, remaining nulls set to zero and latency-percentile selection. Within the method, each side is filtered separately. BARO ranks eligible intersecting indicators by the **maximum signed** post-onset deviation after `RobustScaler` fits the preceding window. The evaluator maps indicators to service prefixes, folds `-db` and keeps each service's first appearance. No labels enter the scorer except the oracle onset. Gold service names enter only when evaluating ranks. [Upstream harness](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/main.py#L190) · [Service mapping](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/RCAEval/benchmark/scoring.py)

| Case | Archive view | Ranked indicators | Gold service rank / services |
|---|---|---:|---:|
| RE1-OB adservice CPU 1 | `data.csv`, upstream selected view | 44 | 1 / 13 |
| RE2-SS catalogue memory 1 | `metrics.csv`, wide raw view | 259 | 2 / 17 |
| RE3-TT authentication F1 1 | `metrics.csv`, wide raw view | 799 | 16 / 73 |

Each invocation returned a nonempty unique metric ranking with finite scores. No Python warnings were recorded during the three method calls with default warning reporting restored. The upstream full-suite harness prefers `simple_metrics.csv` for the last two cases. These ranks therefore measure the implementation on stated inputs. The three development cases and oracle-onset localization task cannot reproduce a paper-wide aggregate, assess detection ability or establish superiority over the earlier independent shift ranker. [Published file-selection tests](https://github.com/phamquiluan/RCAEval/blob/3c3e25f3f50a511beb777117b63ead4acb8fdf5a/tests/test_metric_files.py) · [Results with ranking digests](baro_results.json) · [Driver](baro_sample.py)

With the same environment and `sample_dir` as above, run the driver against a local source snapshot. An existing checkout at the pinned commit can supply `rca_source`. To fetch just the two required files into temporary storage, use the following commands.

```sh
rca_source=$(mktemp -d)
baro_rev=3c3e25f3f50a511beb777117b63ead4acb8fdf5a
for name in RCAEval/e2e/baro.py RCAEval/io/time_series.py; do
  mkdir -p "$rca_source/$(dirname "$name")"
  curl --fail --silent --show-error --location --max-time 30 --max-filesize 100000 \
    "https://raw.githubusercontent.com/phamquiluan/RCAEval/$baro_rev/$name" -o "$rca_source/$name"
done
python3 baro_sample.py "$sample_dir" "$rca_source" > "$sample_dir/baro_results.json"
diff -u baro_results.json "$sample_dir/baro_results.json"
```
