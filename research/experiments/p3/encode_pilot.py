"""Encode the registered development fixture or a single packaging smoke input."""

import argparse
import hashlib
import json
import math
import os
import platform
import stat
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import distributions
from pathlib import Path
from shutil import disk_usage
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
MODEL_FILES = json.loads(
    (Path(__file__).with_name("encoder") / "model-files.json").read_bytes()
)
FIXTURES = {
    "1": (
        "pilot.json",
        "255e11db1e0d534eaab8b2d7b86a79bd28ac8bc9152677f8f9aa7a38c476ae29",
    ),
    "2": (
        "headings.json",
        "b553e621f40528148f9becb44a65f7796257009526a40a23172d99a09548667f",
    ),
}


def encoder_lock() -> Path:
    profiles = {
        ("Darwin", "arm64"): "requirements-macos-arm64.txt",
        ("Linux", "x86_64"): "requirements-linux-x86_64.txt",
    }
    name = profiles.get((platform.system(), platform.machine()))
    if name is None:
        raise ValueError("unqualified_encoder_platform")
    return Path(__file__).with_name("encoder") / name


def locked_versions(lock: Path) -> list[tuple[str, str]]:
    pins = []
    for line in lock.read_text().splitlines():
        if not line or line.startswith((" ", "#")):
            continue
        spec = line.removesuffix("\\").strip()
        if " @ " in spec:
            name, url = spec.split(" @ ")
            wheel = unquote(Path(urlsplit(url).path).name)
            package, version, *_ = wheel.split("-")
            if name != package or not wheel.endswith(".whl"):
                raise ValueError("invalid_encoder_lock")
        else:
            name, version = spec.split("==")
        pins.append((name, version))
    return sorted(pins)


def verify_runtime() -> None:
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:2] != (3, 12)
        or not sys.flags.isolated
        or sys.prefix == sys.base_prefix
    ):
        raise ValueError("unqualified_encoder_runtime")
    config = (Path(sys.prefix) / "pyvenv.cfg").read_text().lower().splitlines()
    if "include-system-site-packages = false" not in config:
        raise ValueError("unqualified_encoder_runtime")
    installed = []
    for dist in distributions():
        location = dist.locate_file("")
        if not isinstance(location, Path) or not location.resolve().is_relative_to(
            Path(sys.prefix).resolve()
        ):
            raise ValueError("external_encoder_package")
        installed.append(
            (dist.metadata["Name"].lower().replace("_", "-"), dist.version)
        )
    if sorted(installed) != locked_versions(encoder_lock()):
        raise ValueError("encoder_packages_changed")


def verify_files(snapshot: Path, stage: Path | None = None) -> None:
    if snapshot.name != REVISION:
        raise ValueError("model_integrity")
    for name, expected in MODEL_FILES.items():
        with os.fdopen(
            os.open(snapshot / name, os.O_RDONLY | os.O_NONBLOCK), "rb"
        ) as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != expected["bytes"]:
                raise ValueError("model_integrity")
            data = source.read(expected["bytes"] + 1)
        if hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise ValueError("model_integrity")
        if stage is not None:
            # Stage exactly the bytes verified above, including HF blob links.
            target = stage / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)


def check_staging_space(volume: Path) -> None:
    stage_bytes = sum(item["bytes"] for item in MODEL_FILES.values())
    if disk_usage(volume).free < 10 * 1024**3 + stage_bytes:
        raise ValueError("encoder_staging_disk_reserve")


@contextmanager
def verified_snapshot(snapshot: Path) -> Iterator[Path]:
    with TemporaryDirectory(prefix="aegis-encoder-") as directory:
        stage = Path(directory)
        check_staging_space(stage)
        verify_files(snapshot, stage)
        yield stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--study-batch", action="store_true")
    mode.add_argument("--check-inputs", action="store_true")
    args = parser.parse_args()
    output = {"model_sha256": MODEL_FILES["model.safetensors"]["sha256"]}
    if args.check_inputs or args.study_batch:
        verify_runtime()
    if args.check_inputs:
        verify_files(args.snapshot)
        print(
            json.dumps(
                {"encoder_lock": encoder_lock().name, "model_revision": REVISION}
            )
        )
        return
    if args.smoke:
        texts = ["Local encoder packaging check"]
    elif args.study_batch:
        # Private evaluator pipe containing only approved passages and query text.
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("invalid_study_batch")
        texts = json.loads(raw)
        if (
            not isinstance(texts, list)
            or not 1 <= len(texts) <= 14
            or not all(isinstance(t, str) and 0 < len(t) <= 4096 for t in texts)
        ):
            raise ValueError("invalid_study_batch")
    else:
        name, digest = FIXTURES[os.environ.get("AEGIS_PILOT_REVISION", "2")]
        raw = (
            Path(__file__).resolve().parents[3] / "fixtures/runbooks" / name
        ).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("fixture_integrity")
        fixture = json.loads(raw)
        output["fixture_sha256"] = digest
        texts = fixture["passages"] + fixture["queries"]

    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    with verified_snapshot(args.snapshot) as stage:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(
            str(stage),
            device="cpu",
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
        vectors = model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        )
    if vectors.shape != (len(texts), 384) or any(
        not math.isclose(math.hypot(*vector), 1, abs_tol=1e-5) for vector in vectors
    ):
        raise ValueError("invalid_embeddings")
    if args.smoke:
        output.update(dimensions=384, inputs=1)
    else:
        output["vectors"] = vectors.tolist()
    print(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    main()
