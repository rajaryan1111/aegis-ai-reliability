"""T05 synthetic acceptance using a disposable, role-separated PostgreSQL lab."""

import hashlib
import json
import random
import tempfile
import time
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import numpy as np
from sklearn.linear_model import LogisticRegression

from aegis.detection import CHANNELS, Window, rank
from aegis.ingestion import UNITS, ingest_registered
from aegis.lab import FIXTURE, connections, control, initialize, provision
from aegis.replay import SCALES, case_windows
from aegis.store import FoundationStore, ScopeDenied
from aegis.study import Scenario, design, observations

SERVICES = [f"svc-{i}" for i in range(6)]


def controls():
    targets = np.array([case.target for case in design() if case.split == "train"])
    inputs = np.tile(np.eye(6), (len(targets), 1))
    binary = (targets[:, None] == np.arange(6)).astype(int).ravel()
    model = LogisticRegression().fit(inputs, binary)
    scores = {
        "prior": np.bincount(targets, minlength=6),
        "identity": model.predict_proba(np.eye(6))[:, 1],
    }
    return {
        name: [SERVICES[i] for i in np.argsort(-values, kind="stable")]
        for name, values in scores.items()
    }


def predict(reference: Window, diagnosis: Window, fitted: dict, seed: int):
    if set(reference.values) != set(SERVICES) or set(diagnosis.values) != set(SERVICES):
        raise ValueError("incomplete inventory")
    scales = dict.fromkeys(SERVICES, SCALES)
    candidates = rank(diagnosis, reference.values, scales)
    aliases = dict(zip(SERVICES, SERVICES[1:] + SERVICES[:1], strict=True))
    original = {alias: service for service, alias in aliases.items()}
    renamed = Window(
        diagnosis.cutoff,
        {aliases[k]: v for k, v in diagnosis.values.items()},
        {aliases[k]: v for k, v in diagnosis.counts.items()},
    )
    blinded = rank(
        renamed, {aliases[k]: v for k, v in reference.values.items()}, scales
    )
    orders = {
        **fitted,
        "lexical": SERVICES,
        "random": random.Random(seed).sample(SERVICES, 6),
        "deviation": [c.service for c in candidates if c.channel != "unobserved"],
        "renamed": [original[c.service] for c in blinded if c.channel != "unobserved"],
    }
    top = candidates[0]
    evidence = asdict(top)
    if top.channel != "unobserved":
        index = CHANNELS.index(top.channel)
        evidence.update(
            reference=reference.values[top.service][index],
            observed=diagnosis.values[top.service][index],
            scale=SCALES[index],
            cutoff=diagnosis.cutoff.isoformat(),
        )
    return orders, evidence


def summarize(ranks: list[int | None]) -> dict:
    def accuracy(k):
        return sum(r is not None and r <= k for r in ranks) / len(ranks)

    return {
        "ranks": ranks,
        "top1": accuracy(1),
        "top3": accuracy(3),
        "top5": accuracy(5),
        "avg_at_5": sum(accuracy(k) for k in range(1, 6)) / 5,
        "mrr": sum(1 / r if r else 0 for r in ranks) / len(ranks),
    }


def seed_cases(writer: FoundationStore, evaluator: FoundationStore, root: Path):
    rng = random.Random(43)
    template = json.loads((FIXTURE / "manifest.json").read_bytes())
    cases = []
    for system in ("gamma", "delta"):
        targets = list(range(6))
        rng.shuffle(targets)
        for index, target in enumerate(targets):
            start = datetime(2026, 2, 1, tzinfo=UTC) + timedelta(minutes=index * 20)
            scenario = Scenario(
                system, target, target % 3, start, "development", rng.getrandbits(64)
            )
            records = []
            for row in observations(scenario):
                records.append(
                    {
                        "stream": row["service"],
                        "metric": row["metric"],
                        "unit": UNITS[row["metric"]],
                        "event_time": row["event_time"].isoformat(),
                        "arrived_at": row["arrived_at"].isoformat(),
                        "value": row["value"],
                    }
                )
            raw = json.dumps(
                {"schema_version": "telemetry.v1", "observations": records}
            ).encode()
            ordinal = f"synthetic-{len(cases):02}"
            manifest = template | {
                "external_case_id": ordinal,
                "source_uri": f"fixture://owned/{ordinal}.json",
                "source_bytes": len(raw),
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "window_start": start.isoformat(),
                "window_end": (start + timedelta(minutes=8)).isoformat(),
                "service_map": [{"stream": s, "service": s} for s in SERVICES],
            }
            prepared = ingest_registered(
                json.dumps(manifest).encode(),
                raw,
                store_root=root,
                tenant_id=writer.tenant_id(),
            )
            key = writer.ingest(prepared)["case_id"]
            evaluator.seal_label(key, {"service": SERVICES[target]})
            cases.append((system, key))
    return cases


def freeze(
    reader: FoundationStore, cases: list[tuple[str, UUID]], root: Path, fitted: dict
) -> bytes:
    predictions = []
    for index, (system, key) in enumerate(cases):
        case, windows = case_windows(reader, key, root)
        orders, top = predict(windows[0], windows[20], fitted, 43 + index)
        predictions.append(
            {
                "system": system,
                "observation_sha256": case["observation_sha256"],
                "orders": orders,
                "top_signal": top,
            }
        )
    return json.dumps(predictions, sort_keys=True, allow_nan=False).encode()


def evaluate(root: Path):
    dsns = connections(root)
    reader = FoundationStore(dsns["a_reader"])
    evaluator = FoundationStore(dsns["a_evaluator"])
    partitions = root / "partitions"
    cases = seed_cases(FoundationStore(dsns["a_ingestor"]), evaluator, partitions)
    try:
        reader.get_label(cases[0][1])
    except ScopeDenied:
        pass
    else:
        raise RuntimeError("reader reached sealed label")
    frozen = freeze(reader, cases, partitions, controls())
    predictions = json.loads(frozen)
    results = {}
    for (system, key), prediction in zip(cases, predictions, strict=True):
        label = evaluator.get_label(key)
        if not label or prediction["system"] != system:
            raise ValueError("invalid evaluation mapping")
        target = label["service"]
        for method, order in prediction["orders"].items():
            if len(order) != len(set(order)) or set(order) - set(SERVICES):
                raise ValueError("invalid candidate")
            position = order.index(target) + 1 if target in order else None
            results.setdefault(system, {}).setdefault(method, []).append(position)
    return {
        "profile": "synthetic-software-acceptance",
        "candidate_count": len(SERVICES),
        "predictions_sha256": hashlib.sha256(frozen).hexdigest(),
        "predictions": predictions,
        "systems": {
            system: {m: summarize(ranks) for m, ranks in arms.items()}
            for system, arms in results.items()
        },
    }


def main():
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="aegis-t05-", dir="/tmp") as tmp:
        root = Path(tmp) / "lab"
        initialize(root)
        control(root, "start")
        try:
            provision(root)
            report = evaluate(root)
        finally:
            control(root, "stop")
    report["elapsed_seconds_excluding_imports"] = round(time.monotonic() - started, 4)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
