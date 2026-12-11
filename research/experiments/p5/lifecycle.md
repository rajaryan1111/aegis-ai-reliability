# Offline model rollback rehearsal

Run from the repository root with Python 3.12 and the existing project dependencies. The three registry tests also need the pinned MLflow SDK. For a temporary SDK environment, use the existing [feasibility constraints](../feasibility/framework-resolution.txt). Set `project_python` to the absolute path of the project interpreter if the checkout shares an environment.

```sh
(
  set -eu
  project_python="${project_python:-$PWD/.venv/bin/python}"
  scratch="$(mktemp -d)"
  trap 'rm -rf "$scratch"' EXIT
  uv venv --no-cache --python "$project_python" "$scratch/sdk"
  uv pip install --no-cache --python "$scratch/sdk/bin/python" --only-binary :all: \
    --constraint research/experiments/feasibility/framework-resolution.txt \
    --default-index https://pypi.org/simple mlflow-skinny
  export PYTHONPATH="$scratch/sdk/lib/python3.12/site-packages"
  export MLFLOW_DISABLE_TELEMETRY=true MLFLOW_ALLOW_FILE_STORE=true
  "$project_python" -m pytest -q tests/test_offline_lifecycle.py
  "$project_python" -m research.experiments.p5.lifecycle
)
```

The test uses one synthetic alpha development case, seed 11783285385725008015, and windows 0 and 20. It binds the P2 manifest, frozen values, development lock, ranker source, units, input windows and historical sealed report to two approved JSON configurations. The second doubles the latency scale for the fixture. No final cohort is scored or used for selection. The deterministic ranker has no text prompt, recorded as a null prompt digest.

The command creates a private file-backed MLflow registry and two runs. It checks both shadow rankings before the first alias change. Each transition verifies the version, run, lineage, local artifact and output, flushes an audit intent to disk, changes the offline alias, then resolves it with a fresh client and reruns the case. The printed history must show versions 1 → 2 → 1. Model digests begin with `7d71e59efa79`, `39382850c856` and `7d71e59efa79`. Output digests begin with `90291ee6ea22`, `9c969f0dafb8` and `90291ee6ea22`. Run IDs vary. The registry, artifacts and audit file are removed on exit.

The separate coverage check flags an absent required channel immediately. It requests review after a missingness increase of at least ten percentage points in each of two consecutive windows with at least 100 observations each and an eligible reference. It rejects mismatched systems, channels and units. These are synthetic boundary tests. Distribution and labelled-performance monitoring, concurrent writers, external audit retention, independent release review and live promotion remain outside this rehearsal.
