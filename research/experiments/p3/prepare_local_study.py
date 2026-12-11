"""Operator bootstrap for the owned fixture in an initialized local P3 lab."""

import argparse
from pathlib import Path
from shutil import disk_usage

import psycopg

from aegis.ingestion import ingest_registered
from aegis.lab import FIXTURE, STATE, connections, register_runbooks
from aegis.replay import replay
from aegis.store import FoundationStore
from research.experiments.p3 import encode_pilot, freeze_grades, study_workflow


def prepare(roles: dict[str, str], partitions: Path, directory: Path):
    with freeze_grades.external_directory(directory, private=True):
        pass
    stage_bytes = sum(item["bytes"] for item in encode_pilot.MODEL_FILES.values())
    if disk_usage(partitions).free < 10 * 1024**3 + stage_bytes:
        raise ValueError("local_lab_disk_reserve")
    with psycopg.connect(roles["admin"]) as db:
        register_runbooks(db, "a")
    store = FoundationStore(roles["a_ingestor"])
    case = ingest_registered(
        (FIXTURE / "manifest.json").read_bytes(),
        (FIXTURE / "telemetry.json").read_bytes(),
        store_root=partitions,
        tenant_id=store.tenant_id(),
    )
    incident = replay(store, store.ingest(case)["case_id"], partitions)
    if incident is None:
        raise ValueError("registered_fixture_has_no_incident")
    plan = study_workflow.inputs(FoundationStore(roles["a_reader"]), incident)
    freeze_grades.publish_private(
        directory, "study-inputs.json", study_workflow.encoded(plan)
    )
    return incident


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_directory", type=Path)
    args = parser.parse_args()
    print(prepare(connections(STATE), STATE / "partitions", args.private_directory))
