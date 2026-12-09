"""Pin the private study inputs, then freeze and compare only after human review."""

import argparse
import hashlib
import json
import os
import platform
import stat
import subprocess
from pathlib import Path
from shutil import disk_usage
from tempfile import gettempdir
from uuid import UUID, uuid4

from aegis.investigation import local_socket_dsn
from aegis.lab import ROOT
from aegis.read_tools import CORPUS_SHA256, scoped_reviewed_passages
from aegis.store import FoundationStore
from research.experiments.p3 import encode_pilot, evaluate_retrieval, freeze_grades


def encoded(record: dict) -> bytes:
    return (
        json.dumps(record, sort_keys=True, allow_nan=False, indent=2).encode() + b"\n"
    )


def inputs(store: FoundationStore, incident: UUID) -> dict:
    if store.can_ingest():
        raise ValueError("reader_required")
    platforms = {
        ("Darwin", "arm64"): "requirements-macos-arm64.txt",
        ("Linux", "x86_64"): "requirements-linux-x86_64.txt",
    }
    lock = platforms.get((platform.system(), platform.machine()))
    if not lock:
        raise ValueError("unqualified_encoder_platform")
    git = ["git", "-C", str(ROOT)]
    if subprocess.check_output([*git, "status", "--porcelain", "--untracked-files=no"]):
        raise ValueError("modified_tracked_checkout")
    revision = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    pool = scoped_reviewed_passages(store, incident, registered=True)
    order = [pool[key]["content_sha256"] for key in sorted(pool)]
    expected = {row[2] for row in freeze_grades.template_rows()}
    if len(order) != len(expected) or set(order) != expected:
        raise ValueError("corpus_mismatch")
    return {
        "incident_id": str(incident),
        "analysis_commit": revision,
        "app_lock_sha256": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
        "encoder_lock": lock,
        "encoder_lock_sha256": hashlib.sha256(
            (Path(__file__).with_name("encoder") / lock).read_bytes()
        ).hexdigest(),
        "model_revision": encode_pilot.REVISION,
        "model_sha256": encode_pilot.MODEL_FILES["model.safetensors"]["sha256"],
        "template_sha256": freeze_grades.TEMPLATE_SHA256,
        "corpus_sha256": CORPUS_SHA256,
        "registered_passage_ids": [str(key) for key in sorted(pool)],
        "passage_sha256_by_uuid_order": order,
    }


def finish(store, incident, directory, completed_csv, encoder_python, snapshot):
    plan = inputs(store, incident)
    raw = encoded(plan)
    with freeze_grades.external_directory(directory, private=True) as fd:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open("study-inputs.json", flags, dir_fd=fd), "rb") as f:
            info = os.fstat(f.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or stat.S_IMODE(info.st_mode) != 0o400
                or info.st_uid != os.getuid()
                or f.read(len(raw) + 1) != raw
            ):
                raise ValueError("study_inputs_changed")
    receipt = freeze_grades.freeze(completed_csv, directory)
    receipt["study_inputs_sha256"] = hashlib.sha256(raw).hexdigest()
    freeze_grades.publish_private(directory, "intake-receipt.json", encoded(receipt))
    timings: dict[str, int] = {}
    result = evaluate_retrieval.evaluate(
        store,
        incident,
        directory,
        receipt["grades_sha256"],
        compare=(encoder_python, snapshot),
        durations_ns=timings,
    )
    if any(
        result[key] != plan[key]
        for key in (
            "incident_id",
            "model_revision",
            "model_sha256",
            "template_sha256",
            "corpus_sha256",
            "passage_sha256_by_uuid_order",
        )
    ):
        raise ValueError("study_inputs_changed")
    freeze_grades.publish_private(directory, "comparison.json", encoded(result))
    freeze_grades.publish_private(
        directory,
        f"timing-{uuid4().hex}.json",
        encoded(
            {"result_sha256": result["result_sha256"], "batch_duration_ns": timings}
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode in ("prepare", "finish"):
        cmd = modes.add_parser(mode)
        cmd.add_argument("incident", type=UUID)
        cmd.add_argument("private_directory", type=Path)
        if mode == "finish":
            cmd.add_argument("completed_csv", type=Path)
            cmd.add_argument("encoder_python", type=Path)
            cmd.add_argument("snapshot", type=Path)
            cmd.add_argument(
                "--independence-confirmed", action="store_true", required=True
            )
    args = parser.parse_args()
    store = FoundationStore(local_socket_dsn(os.environ["AEGIS_RUN_DSN"]))
    if args.mode == "prepare":
        freeze_grades.publish_private(
            args.private_directory,
            "study-inputs.json",
            encoded(inputs(store, args.incident)),
        )
    else:
        stage_bytes = sum(item["bytes"] for item in encode_pilot.MODEL_FILES.values())
        if disk_usage(gettempdir()).free < 10 * 1024**3 + stage_bytes:
            raise ValueError("encoder_staging_disk_reserve")
        finish(
            store,
            args.incident,
            args.private_directory,
            args.completed_csv,
            args.encoder_python,
            args.snapshot,
        )


if __name__ == "__main__":
    main()
