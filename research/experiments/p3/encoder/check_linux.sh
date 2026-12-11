#!/usr/bin/env bash
# Run from the repository root with uv and CPython 3.12 available.
set -euo pipefail
[[ "$(uname -sm)" == "Linux x86_64" ]]
work=$(mktemp -d "${TMPDIR:-/tmp}/aegis-encoder.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
export UV_CACHE_DIR="$work/uv-cache" HF_HOME="$work/hf-cache" TMPDIR="$work"
export XDG_CACHE_HOME="$work/cache" UV_CONCURRENT_DOWNLOADS=1
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_PROGRESS_BARS=1
export OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
profile=research/experiments/p3/encoder
# The measured fresh environment plus cache used 1.21 GiB. Include staging headroom.
check_space() {
  local available
  available=$(df -Pk "$work" | awk 'END {print $4}')
  printf 'Free KiB: %s; required KiB: %s\n' "$available" "$1"
  ((available >= $1)) || { echo "Insufficient disk for Linux encoder check" >&2; return 1; }
}
reserve=$((10 * 1024 * 1024))
check_space "$((reserve + 1536 * 1024))"
uv venv --no-config --no-python-downloads --python 3.12 "$work/venv"
py="$work/venv/bin/python"
uv pip sync --no-config --no-python-downloads --default-index https://pypi.org/simple \
  --no-cache --only-binary :all: --require-hashes --strict --python "$py" "$profile/requirements-linux-x86_64.txt"
uv pip check --no-config --python "$py"

# One downloaded snapshot and one private verified copy are under 180 MiB.
check_space "$((reserve + 200 * 1024))"
snapshot=$("$py" -I - "$work" <<'PY'
import runpy
import sys
from importlib.metadata import distributions
from pathlib import Path

import torch
from huggingface_hub import snapshot_download

if torch.__version__ != "2.14.1+cpu" or torch.version.cuda is not None:
    raise RuntimeError("expected_linux_cpu_build")
packages = list(distributions())
if len(packages) != 45 or not all(Path(d.locate_file("")).is_relative_to(sys.prefix) for d in packages):
    raise RuntimeError("unexpected_encoder_environment")
encoder = runpy.run_path("research/experiments/p3/encode_pilot.py")
root = Path(sys.argv[1]) / encoder["REVISION"]
snapshot_download(
    "sentence-transformers/all-MiniLM-L6-v2", revision=encoder["REVISION"],
    allow_patterns=list(encoder["MODEL_FILES"]), local_dir=root, token=False, max_workers=1,
)
print(root)
PY
)
export HF_HUB_OFFLINE=1
"$py" -I research/experiments/p3/encode_pilot.py "$snapshot" --check-inputs
/usr/bin/time -f 'wall_seconds=%e peak_rss_kib=%M swaps=%W' \
  "$py" -I research/experiments/p3/encode_pilot.py "$snapshot" --smoke
venv_kib=$(du -sk "$work/venv" | cut -f1)
total_kib=$(du -sk "$work" | cut -f1)
printf 'venv_kib=%s total_kib=%s other_kib=%s\n' "$venv_kib" "$total_kib" "$((total_kib - venv_kib))"
check_space "$reserve"
