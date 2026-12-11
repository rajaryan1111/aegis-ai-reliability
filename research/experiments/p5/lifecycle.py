"""Offline T15 rehearsal. No serving process, model deserialization or final-cohort scoring."""

import hashlib
import json
import os
import stat
import tempfile
from dataclasses import asdict, dataclass
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

from aegis import detection
from aegis.detection import CHANNELS, Window, rank
from aegis.ingestion import UNITS
from aegis.replay import SCALES
from aegis.study import design, simulate

P2 = Path(__file__).resolve().parents[1] / "p2"
NAME = "synthetic-deviation"
ALIAS = "offline"
# Reviewed fixture configurations and exact shadow rankings, never selected on final data.
APPROVED = {
    SCALES: "90291ee6ea225d38d6cc7c38f10d86e0bae376833e7c08ffebc6d77f5292fd3b",
    (
        2.0,
        0.01,
        1.0,
    ): "9c969f0dafb8368e0b75a8aa6c982032b12fde949af182f5641636c3cf1af5b5",
}


TRUSTED = {
    "7d71e59efa7919ba18988860d968d477857d8312f70d558ee4792b202dd16131",
    "39382850c8561ac24b9984ff16b7d0750cceccfa9bbd53416fb59d77c285c0eb",
}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encode(data) -> bytes:
    return json.dumps(data, sort_keys=True, default=str, allow_nan=False).encode()


def fixture():
    raw = (P2 / "development.json").read_bytes()
    if (
        digest(raw)
        != "394ff09e8af65abc9aef3ab9247d39b6d983849d99f98250de14bf6ca8b445f7"
    ):
        raise ValueError("development report integrity")
    report = json.loads(raw)
    plan = design()
    manifest = digest(encode([asdict(c) for c in plan]))
    lock = digest((P2 / "development.uv.lock").read_bytes())
    if manifest != report["manifest_sha256"] or lock != report["lock_sha256"]:
        raise ValueError("P2 provenance integrity")
    case = next(c for c in plan if c.split == "development")
    windows = simulate(case)
    reference, diagnosis = windows[0], windows[20]
    lineage = {
        "format": "aegis.deviation.v1",
        "producer": "p5-offline-fixture",
        "development_revision": "64c8826b2b9d126cf54fa17a485fcc534096f835",
        "manifest_sha256": manifest,
        "lock_sha256": lock,
        "ranker_sha256": digest(Path(detection.__file__).read_bytes()),
        "sealed_report_sha256": digest((P2 / "sealed.json").read_bytes()),
        "input_sha256": digest(encode([asdict(reference), asdict(diagnosis)])),
        "split": case.split,
        "system": case.system,
        "seed": case.seed,
        "channels": CHANNELS,
        "units": UNITS,
        "prompt_sha256": None,
    }
    return reference, diagnosis, lineage


def register_file(root: Path, scales: tuple, lineage: dict) -> Path:
    if scales not in APPROVED:
        raise ValueError("unapproved scales")
    raw = encode(lineage | {"scales": scales})
    path = root / digest(raw)
    with path.open("xb") as stream:
        stream.write(raw)
    return path


def replay(path: Path, reference: Window, diagnosis: Window) -> str:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("artifact integrity")
        raw = stream.read(4097)
    if len(raw) > 4096 or digest(raw) != path.name:
        raise ValueError("artifact integrity")
    if path.name not in TRUSTED:
        raise ValueError("unapproved artifact")
    model = json.loads(raw)
    if digest(encode([asdict(reference), asdict(diagnosis)])) != model["input_sha256"]:
        raise ValueError("case integrity")
    scales = tuple(model["scales"])
    ranking = rank(diagnosis, reference.values, dict.fromkeys(reference.values, scales))
    output = digest(encode([asdict(c) for c in ranking]))
    if output != APPROVED[scales]:
        raise ValueError("shadow ranking changed")
    return output


def audit(root: Path, entry: dict) -> None:
    with (root / "audit.jsonl").open("ab") as stream:
        stream.write(encode(entry) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def rehearse() -> dict:
    if (
        os.getenv("MLFLOW_DISABLE_TELEMETRY") != "true"
        or os.getenv("MLFLOW_ALLOW_FILE_STORE") != "true"
    ):
        raise ValueError("require offline MLflow settings")
    if version("mlflow-skinny") != "3.18.0":
        raise ValueError("unreviewed MLflow version")
    client_type = import_module("mlflow").MlflowClient
    reference, diagnosis, lineage = fixture()
    with tempfile.TemporaryDirectory(prefix="aegis-t15-") as directory:
        root = Path(directory)
        uri = (root / "registry").as_uri()
        client = client_type(tracking_uri=uri, registry_uri=uri)
        experiment = client.create_experiment(NAME)
        client.create_registered_model(NAME)
        versions = []
        for scales in APPROVED:
            path = register_file(root, scales, lineage)
            shadow = replay(path, reference, diagnosis)
            tags = {"model_sha256": path.name, "input_sha256": lineage["input_sha256"]}
            run_id = client.create_run(experiment, tags=tags).info.run_id
            client.log_param(run_id, "lineage", encode(lineage).decode())
            client.set_terminated(run_id)
            registered = client.create_model_version(
                NAME, source=path.as_uri(), run_id=run_id, tags=tags
            )
            versions.append((int(registered.version), run_id, path, shadow, tags))

        history = []
        for number, run_id, path, shadow, tags in [*versions, versions[0]]:
            entry = {
                "version": number,
                "run_id": run_id,
                "previous_sha256": history[-1]["model_sha256"] if history else None,
                "model_sha256": path.name,
                "output_sha256": shadow,
            }
            for phase in ("preflight", "resolve"):
                reader = client_type(tracking_uri=uri, registry_uri=uri)
                current = (
                    reader.get_model_version(NAME, number)
                    if phase == "preflight"
                    else reader.get_model_version_by_alias(NAME, ALIAS)
                )
                if (
                    int(current.version) != number
                    or current.run_id != run_id
                    or current.source != path.as_uri()
                    or current.tags != tags
                    or reader.get_run(run_id).data.params["lineage"]
                    != encode(lineage).decode()
                ):
                    raise ValueError("registry provenance mismatch")
                if replay(path, reference, diagnosis) != shadow:
                    raise ValueError("replay mismatch")
                if phase == "preflight":
                    audit(root, entry)
                    client.set_registered_model_alias(NAME, ALIAS, number)
            history.append(entry)
        if (root / "audit.jsonl").read_bytes() != b"".join(
            encode(e) + b"\n" for e in history
        ):
            raise ValueError("audit mismatch")
        return {"lineage": lineage, "history": history}


@dataclass(frozen=True)
class Coverage:
    system: str
    channel: str
    unit: str
    total: int
    missing: int


def drift(reference: Coverage, previous: Coverage, current: Coverage) -> str:
    """Evaluate one required channel over two consecutive windows, without retraining."""
    for sample in (reference, previous, current):
        if (
            not sample.system
            or sample.system != reference.system
            or sample.channel != reference.channel
            or sample.channel not in UNITS
            or sample.unit != UNITS[sample.channel]
        ):
            raise ValueError("coverage scope")
        if (
            type(sample.total) is not int
            or type(sample.missing) is not int
            or not 0 <= sample.missing <= sample.total
        ):
            raise ValueError("invalid counts")
    if current.missing == current.total:
        return "missing_channel"
    if min(reference.total, previous.total, current.total) < 100:
        return "insufficient"
    if all(
        10 * (s.missing * reference.total - reference.missing * s.total)
        >= s.total * reference.total
        for s in (previous, current)
    ):
        return "review"
    return "stable"


if __name__ == "__main__":
    print(json.dumps(rehearse(), indent=2))
