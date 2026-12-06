# Bounded feasibility record · 6 December 2026

These research fixtures run independently on the [audited M3 Mac](../../verification/HARDWARE_AUDIT.md). Timings are individual observations, including within-case imports and excluding environment setup, compilation and cache discovery. Darwin `ru_maxrss` reports bytes. MiB below are rounded, for the Python process unless identified as maximum child. Neither captures full system memory, summed descendants or complete GPU allocations. The repeated case families make Wilson intervals descriptive. A fresh run may have different latency, RSS and model outputs.

| R7 | Objective, input and expected outcome | Observed result | Seconds / peak MiB | Scope and next check |
|---|---|---|---|---|
| 1 | PostgreSQL 16.16 transaction should sum two integers and pgvector 0.8.7 should choose ID 2 for [0, 0.9] | Native sum 3, extension absent. Isolated staged build returned sum 3, exact nearest ID 2 and identical distance 0. Cluster files 41,003,412 bytes. | Native 0.863 / 46.4 child. Staged 3.455 / 46.4 child | Private socket, two 2D vectors. No concurrent or indexed workload. |
| 2 | OTel SDK 1.45.2 should export a checkout parent, database child and request count | Both IDs linked, counter 1 | 0.110 / 29.1 | In-memory exporters. Collector path remains open. |
| 3 | Minimal OTel Docker profile, peak and ten-minute steady RAM and disk delta | Blocked. No working daemon, CLI or known VM allocation. | Unavailable | [Service limits and measurement protocol](../../verification/HARDWARE_AUDIT.md). Use E2 until a provisioned runner is available. |
| 4 | Load a real RCAEval sample, verify labels, telemetry and missingness | Governed by the [dataset audit](../../verification/DATASET_AUDIT.md), including actual coverage and any access blockers | See that record | Synthetic E5 cannot establish a published result. |
| 5 | Isolation Forest should rank synthetic shifts above independent normal points | AUROC 0.95000, average precision 0.75624. Fit 256 normal 4D windows, test 100 normal and 20 shifted +3 in two dimensions. | 9.130 / 163.8 | Seed 42, 40 trees, 128 samples, single job. Synthetic separation only. |
| 6 | A GRU should reduce next-value training MSE on 300 sine samples, seed 42 | CPU 0.729011 → 0.013937, test 0.016445. Host MPS reached the same rounded values. | CPU 3.718 / 276.6. MPS 5.844 / 355.1 | Eight-step input, eight hidden units, Adam 0.03, 24 steps, 180 train and 92 later test windows with a gap. Sandbox masked MPS. No speedup claim. |
| 7 | LangGraph interrupt should survive a process exit and resume on the same thread | SQLite next node `gate`, fresh process resumed `reviewed`, no pending nodes | 4.323 / 95.7 child | Synthetic state only. Check contention, access and replay in the database before production use. |
| 8 | Require exactly one allowed JSON route in each of 50 outputs | 50/50 structurally valid, 32/50 correct, 95% Wilson 50.14–75.86% for correctness | 14.755 / shared run | Correct counts out of ten were metrics 10, logs 8, traces 8, runbooks 6, abstain 0. |
| 9 | Require exactly one native tool selection with empty arguments, matching the scripted route | 0/50 qualifying selections, correctness interval 0–7.13% | 16.595 / 1,068.8 child across both modes | Combined wall 32.569 s including startup. Invalid outcomes collapse to null. No causal attribution to model, template or token cap. |
| 10 | Encode four synthetic runbook sentences and four matching queries with cached MiniLM | 384 dimensions. Exact cosine search returned IDs 0,1,2,3 in order. All four matched. | 7.676 / 462.8 | No hard negatives, retrieval benchmark or tenant filtering. |
| 11 | Recover a synthetic MLflow run with seed 42, metric 0.75 and synthetic tag in a new client | Retrieved all fields and FINISHED. Separate SQLite checksum round trip also passed. | 3.035 / 103.8 child. SQLite 0.003 / 20.6 | The metric is a fixture value. File store temporarily enabled. |
| 12 | Pydantic 2.14.4 should accept a bounded metric read and reject six malformed or over-scoped objects | 7/7 expectations matched, including extra tenant field, missing window, coercion, forbidden operation and both bounds | 0.089 / 31.9 | Syntax validation alone confers no authorization. |

## Reproduction

Run from this directory. [Probes](probes.py) print a JSON observation per invocation. Use existing trusted dependencies from the [version report](../../verification/COMPATIBILITY_REPORT.md). The original ML host used a bundled Python 3.12.16 with NumPy and extracted wheels already present in the uv cache. [The cache helper](read_cached_wheels.py) appends compatible cached dependency directories for this specific host. In a prepared equivalent environment omit the helper and its package argument. Model revision and generation digest are fixed by the commands and [routing record](routing-results.json).

```sh
python3.11 probes.py spans
python3.11 probes.py validation
python3.12 probes.py tracking
python3.12 probes.py postgres
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mlpy="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python"
"$mlpy" read_cached_wheels.py scikit-learn probes.py anomaly
"$mlpy" read_cached_wheels.py torch probes.py neural
"$mlpy" read_cached_wheels.py torch probes.py neural mps
"$mlpy" read_cached_wheels.py sentence-transformers probes.py embeddings "$HOME/.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
python3.12 local_routing.py
```

[Routing script](local_routing.py) uses the one existing local model, a private ephemeral loopback port, cloud disabled, temperature 0, seed 42, 1,024 context, 36 generated tokens, two threads, one model, one request at a time and a 220 s loop cutoff with 25 s request timeout. Five intents × five requests × two service contexts give 50 fixtures per mode. Each case has its own prompt. The route names are inert and never dispatched. A longer generation budget or differently trained model requires its own report. Two additional models were unavailable locally. The JSON contains exact model digest, fixture hash, outputs reduced to selected names and timings.

### Private dependency and process fixtures

The [resolution](framework-resolution.txt) used uv 0.13.10 with wheel builds disabled. The LangGraph and MLflow tests used the 70-distribution subset selected by the three libraries below. Use a fresh scratch directory for the temporary environments. No changes to the system Python or existing database are required. [Restart script](persistence.py) gives each child 25 seconds and removes the synthetic data on exit.

```sh
scratch=$(mktemp -d /private/tmp/aegis-feas.XXXXXX)
export UV_CACHE_DIR="$scratch/uv" UV_PYTHON_DOWNLOADS=never
uv pip compile framework-inputs.in --python-version 3.12 --python-platform aarch64-apple-darwin --only-binary :all: --default-index https://pypi.org/simple --no-header --no-annotate --output-file "$scratch/current.txt"
uv venv --python 3.12 "$scratch/sdk"
uv pip install --python "$scratch/sdk/bin/python" --only-binary :all: --constraint framework-resolution.txt --default-index https://pypi.org/simple langgraph langgraph-checkpoint-sqlite mlflow-skinny
"$scratch/sdk/bin/python" persistence.py langgraph
"$scratch/sdk/bin/python" persistence.py mlflow
```

### Isolated pgvector build

The native Homebrew 16.16 server lacked `vector.control`. Its build config referenced a missing MacOSX26 SDK. Passing the existing SDK root fixed compilation, with Clang warnings about unsupported syslog format attributes in PostgreSQL headers. A flat copy of the binaries retained the original library paths. [The staging script](stage_pgvector.py) preserves the Homebrew prefix layout for the private copy. It expects the exact observed version and macOS bundle extension. Use a fresh scratch directory as above, review the source, and compare the SHA-256 before extracting. Archive digest was `cac0b10c360f05b2d521200105ba3697e773d4cd3731f5a915a7e37ebe0bea85`. A checksum records observed bytes. Review publisher provenance independently before reuse.

```sh
curl --proto '=https' -fsSL --max-time 15 --max-filesize 600000 -o "$scratch/vector.tgz" https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v0.8.7
shasum -a 256 "$scratch/vector.tgz"
python3.12 -c 'import sys,tarfile; tarfile.open(sys.argv[1]).extractall(sys.argv[2],filter="data")' "$scratch/vector.tgz" "$scratch"
make -C "$scratch/pgvector-0.8.7" -j2 OPTFLAGS= PG_SYSROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk
python3.12 stage_pgvector.py "$scratch/pgvector-0.8.7" "$scratch/prefix"
env PATH="$scratch/prefix/Cellar/postgresql@16/16.16/bin:/opt/homebrew/bin:/usr/bin:/bin" python3.12 probes.py postgres
```

The cluster fixture disables TCP, uses a private temporary directory with one Unix socket, 16 MB shared buffers, eight connections and 25 s per command. It explicitly stops its instance and disposes of its test data. The probe uses 2D exact distance with a known answer. Replication, extension upgrades, migration grants and indexed scale require separate checks. The Python environment and staged tree occupied about 83 and 26 MiB respectively, with a separate roughly 102 MiB uv cache during the run. Computation used fixed-size inputs, no container downloads and zero hosted inference calls.
