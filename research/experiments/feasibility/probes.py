"""Independent, offline smoke experiments. Run one case per interpreter on macOS."""

import hashlib
import json
import resource
import sqlite3
import sys
import tempfile
import time
from pathlib import Path


def postgres():
    """Start only a disposable fixture on a private Unix socket."""
    import os
    import subprocess

    def cmd(*args):
        return subprocess.run(
            args,
            check=True,
            capture_output=True,
            text=True,
            timeout=25,
            env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
        ).stdout.strip()

    with tempfile.TemporaryDirectory(prefix="aeg-pg-", dir="/private/tmp") as tmp:
        data = str(Path(tmp) / "data")
        cmd(
            "initdb",
            "-D",
            data,
            "--no-locale",
            "--encoding=UTF8",
            "-U",
            "probe",
            "--auth-local=trust",
            "--auth-host=reject",
        )
        cmd(
            "pg_ctl",
            "-D",
            data,
            "-l",
            str(Path(tmp) / "pg.log"),
            "-w",
            "start",
            "-o",
            f"-k {tmp} -h '' -p 55432 -c shared_buffers=16MB -c max_connections=8",
        )
        try:

            def query(sql):
                return cmd(
                    "psql",
                    "-X",
                    "-qAt",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-h",
                    tmp,
                    "-p",
                    "55432",
                    "-U",
                    "probe",
                    "-d",
                    "postgres",
                    "-c",
                    sql,
                )

            transaction = query(
                "CREATE TABLE samples (n integer); INSERT INTO samples VALUES (1),(2); SELECT sum(n) FROM samples"
            )
            vector = query(
                "SELECT default_version FROM pg_available_extensions WHERE name='vector'"
            )
            distance = nearest = None
            if vector:
                query("CREATE EXTENSION vector")
                nearest = query(
                    "CREATE TABLE embedding(id int, v vector(2)); INSERT INTO embedding VALUES (1,'[1,0]'),(2,'[0,1]'); SELECT id FROM embedding ORDER BY v <-> '[0,0.9]' LIMIT 1"
                )
                distance = query("SELECT '[1,0]'::vector <-> '[1,0]'::vector")
            disk = sum(p.stat().st_size for p in Path(data).rglob("*") if p.is_file())
            return {
                "postgres": query("SHOW server_version"),
                "sum": int(transaction),
                "disk_file_bytes": disk,
                "vector_available_version": vector or None,
                "identical_vector_distance": distance,
                "nearest_id": nearest,
            }
        finally:
            cmd("pg_ctl", "-D", data, "-w", "stop", "-m", "fast")


def spans():
    from importlib.metadata import version

    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader, NumberDataPoint
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    res = Resource.create({"service.name": "aegis-fixture"})
    provider = TracerProvider(resource=res)
    out = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(out))
    tr = provider.get_tracer("feasibility")
    meter_reader = InMemoryMetricReader()
    metrics = MeterProvider(resource=res, metric_readers=[meter_reader])
    counter = metrics.get_meter("feasibility").create_counter("fixture.requests")
    with tr.start_as_current_span("checkout"), tr.start_as_current_span("database"):
        counter.add(1)
    child, parent = out.get_finished_spans()
    batch = meter_reader.get_metrics_data()
    assert batch is not None
    assert child.context is not None and parent.context is not None
    assert child.parent is not None
    metric = batch.resource_metrics[0].scope_metrics[0].metrics[0]
    point = metric.data.data_points[0]
    assert isinstance(point, NumberDataPoint)
    result = {
        "sdk": version("opentelemetry-sdk"),
        "spans": [child.name, parent.name],
        "same_trace": child.context.trace_id == parent.context.trace_id,
        "parent_id_matches": child.parent.span_id == parent.context.span_id,
        "counter_value": point.value,
    }
    provider.shutdown()
    metrics.shutdown()
    assert (
        result["parent_id_matches"]
        and result["same_trace"]
        and result["counter_value"] == 1
    )
    return result


def anomaly():
    import numpy as np
    import sklearn
    from sklearn.ensemble import IsolationForest
    from sklearn.metrics import average_precision_score, roc_auc_score

    rng = np.random.default_rng(42)
    train = rng.normal(0, 1, (256, 4))
    normal = rng.normal(0, 1, (100, 4))
    fault = rng.normal(0, 1, (20, 4))
    fault[:, :2] += 3
    labels = np.r_[np.zeros(len(normal)), np.ones(len(fault))]
    model = IsolationForest(n_estimators=40, random_state=42, n_jobs=1)
    model.set_params(max_samples=128)
    scores = -model.fit(train).score_samples(np.vstack([normal, fault]))
    return {
        "sklearn": sklearn.__version__,
        "numpy": np.__version__,
        "fit": len(train),
        "test": len(labels),
        "auroc": round(roc_auc_score(labels, scores), 5),
        "average_precision": round(average_precision_score(labels, scores), 5),
    }


def neural():
    import torch
    from torch import nn

    torch.set_num_threads(1)
    torch.manual_seed(42)
    device = sys.argv[2] if len(sys.argv) > 2 else "cpu"
    x = torch.sin(torch.arange(300, dtype=torch.float32) * 0.09)
    windows = x.unfold(0, 9, 1)
    values, targets = windows[:, :8].unsqueeze(-1).to(device), windows[:, 8].to(device)
    encoder = nn.GRU(1, 8, batch_first=True).to(device)
    head = nn.Linear(8, 1).to(device)
    opt = torch.optim.Adam([*encoder.parameters(), *head.parameters()], lr=0.03)

    def loss(rows):
        states, _ = encoder(values[rows])
        return nn.functional.mse_loss(head(states[:, -1]).squeeze(1), targets[rows])

    first = loss(slice(0, 180)).item()
    for _ in range(24):
        opt.zero_grad()
        err = loss(slice(0, 180))
        err.backward()
        opt.step()
    last = loss(slice(0, 180)).item()
    assert last < first
    return {
        "torch": torch.__version__,
        "mps_built": torch.backends.mps.is_built(),
        "mps_available": torch.backends.mps.is_available(),
        "device": device,
        "steps": 24,
        "train_windows": 180,
        "test_windows": 92,
        "initial_train_mse": first,
        "final_train_mse": last,
        "heldout_mse": loss(slice(200, None)).item(),
    }


def embeddings():
    import numpy as np
    from sentence_transformers import SentenceTransformer, __version__

    snapshot = Path(sys.argv[2])
    model = SentenceTransformer(
        str(snapshot), device="cpu", local_files_only=True, trust_remote_code=False
    )
    docs = [
        "A saturated connection pool makes database queries wait.",
        "Expired TLS certificates cause a handshake failure.",
        "Queue workers have fallen behind the incoming message rate.",
        "Memory allocation grew until the container was killed.",
    ]
    queries = [
        "Requests wait because all database connections are busy.",
        "Why does TLS certificate validation fail?",
        "The backlog of unprocessed messages is growing.",
        "Container terminated after exhausting memory.",
    ]
    corpus, questions = (
        model.encode(items, normalize_embeddings=True, show_progress_bar=False)
        for items in (docs, queries)
    )
    sims = np.asarray(questions @ corpus.T)
    hits = sims.argmax(1).tolist()
    return {
        "sentence_transformers": __version__,
        "snapshot": snapshot.name,
        "dimensions": int(corpus.shape[1]),
        "top1_ids_zero_based": hits,
        "matched": sum(k == v for k, v in enumerate(hits)),
        "top1_cosines": sims.max(1).round(4).tolist(),
        "corpus_size": len(docs),
    }


def tracking():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "runs.sqlite"
        run = {
            "dataset_sha256": hashlib.sha256(b"AEGIS-immutable-fixture-v1").hexdigest(),
            "model": "synthetic-threshold-v1",
            "seed": 42,
            "metric": "accuracy",
            "value": 0.75,
        }
        payload = json.dumps(run, sort_keys=True)
        run_id = hashlib.sha256(payload.encode()).hexdigest()
        conn = sqlite3.connect(path)
        with conn:
            conn.execute(
                "CREATE TABLE runs (run_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            conn.execute("INSERT INTO runs VALUES (?,?)", (run_id, payload))
        conn.close()
        conn = sqlite3.connect(path)
        stored = conn.execute(
            "SELECT payload FROM runs WHERE run_id=?", (run_id,)
        ).fetchone()
        conn.close()
        assert stored and json.loads(stored[0]) == run
        return {
            "sqlite": sqlite3.sqlite_version,
            "run_id": run_id,
            "payload_roundtrip": True,
            "recorded_fixture_metric": run["value"],
        }


def validation():
    from typing import Literal

    from pydantic import BaseModel, ConfigDict, Field, ValidationError, __version__

    class EvidenceRequest(BaseModel):
        model_config = ConfigDict(strict=True, extra="forbid")
        operation: Literal["read_metrics", "read_logs"]
        window_seconds: int = Field(ge=1, le=300)

    attempts = [
        ({"operation": "read_metrics", "window_seconds": 60}, True),
        ({"operation": "read_logs", "window_seconds": "30"}, False),
        ({"operation": "delete", "window_seconds": 2}, False),
        ({"operation": "read_metrics", "window_seconds": 301}, False),
        ({"operation": "read_metrics", "window_seconds": 0}, False),
        (
            {
                "operation": "read_logs",
                "window_seconds": 30,
                "tenant": "outside-fixture",
            },
            False,
        ),
        ({"operation": "read_logs"}, False),
    ]
    actual = []
    for obj, expected in attempts:
        try:
            EvidenceRequest.model_validate(obj)
            accepted = True
        except ValidationError:
            accepted = False
        actual.append(accepted)
        assert accepted == expected
    return {
        "pydantic": __version__,
        "accepted": actual,
        "expected_matches": len(attempts),
    }


CASES = {
    "postgres": postgres,
    "spans": spans,
    "anomaly": anomaly,
    "neural": neural,
    "embeddings": embeddings,
    "tracking": tracking,
    "validation": validation,
}
if __name__ == "__main__":
    start = time.perf_counter()
    case = sys.argv[1]
    payload = CASES[case]()
    result = {
        "case": case,
        "python": sys.version.split()[0],
        "seconds": round(time.perf_counter() - start, 4),
        "process_peak_rss_bytes_darwin": resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss,
        "child_max_rss_bytes_darwin": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
        "result": payload,
    }
    print(json.dumps(result, sort_keys=True))
