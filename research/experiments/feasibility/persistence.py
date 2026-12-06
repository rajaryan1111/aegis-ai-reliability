"""Prove LangGraph restart and MLflow local run persistence using two fresh clients."""

import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import TypedDict


class State(TypedDict):
    ticket: str
    disposition: str


def graph_worker(directory, phase):
    from langchain_core.runnables import RunnableConfig
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command, interrupt

    def gate(state):
        decision = interrupt({"ticket": state["ticket"]})
        return {"disposition": decision}

    with SqliteSaver.from_conn_string(
        str(directory / "fixture.sqlite")
    ) as checkpointer:
        builder = StateGraph(State)
        builder.add_node("gate", gate)
        builder.add_edge(START, "gate")
        builder.add_edge("gate", END)
        graph = builder.compile(checkpointer=checkpointer)
        config: RunnableConfig = {"configurable": {"thread_id": "fixture-01"}}
        if phase == "write":
            graph.invoke(
                {"ticket": "synthetic-fixture", "disposition": "pending"}, config
            )
            assert graph.get_state(config).next == ("gate",)
            return {"next": ["gate"]}
        assert graph.get_state(config).next == ("gate",)
        result = graph.invoke(Command(resume="reviewed"), config)
        assert result["disposition"] == "reviewed" and not graph.get_state(config).next
        return {"next": [], "disposition": result["disposition"]}


def mlflow_worker(directory, phase):
    import mlflow

    uri = (directory / "mlruns").as_uri()
    mlflow.set_tracking_uri(uri)
    if phase == "write":
        mlflow.set_experiment("AEGIS-fixture")
        with mlflow.start_run() as run:
            mlflow.log_param("seed", 42)
            mlflow.log_metric("fixture_score", 0.75)
            mlflow.set_tag("synthetic", "true")
            (directory / "run-id").write_text(run.info.run_id)
        return {"written": True}
    stored = mlflow.tracking.MlflowClient(tracking_uri=uri).get_run(
        (directory / "run-id").read_text()
    )
    assert (
        stored.data.params["seed"] == "42"
        and stored.data.metrics["fixture_score"] == 0.75
    )
    assert stored.data.tags["synthetic"] == "true" and stored.info.status == "FINISHED"
    return {"retrieved_seed": 42, "fixture_score": 0.75, "state": stored.info.status}


def main():
    name = sys.argv[1]
    if len(sys.argv) == 4:
        worker = {"langgraph": graph_worker, "mlflow": mlflow_worker}[name]
        print(json.dumps(worker(Path(sys.argv[2]), sys.argv[3])))
        return
    from importlib.metadata import version

    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        phases = []
        for phase in ("write", "read"):
            env = {
                **os.environ,
                "MLFLOW_ALLOW_FILE_STORE": "true",
                "MLFLOW_DISABLE_TELEMETRY": "true",
                "LANGSMITH_TRACING": "false",
                "LANGCHAIN_TRACING_V2": "false",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            proc = subprocess.run(
                [sys.executable, __file__, name, tmp, phase],
                check=False,
                capture_output=True,
                text=True,
                env=env,
                timeout=25,
            )
            if proc.returncode:
                raise RuntimeError(proc.stderr[-3000:])
            phases.append(json.loads(proc.stdout))
    print(
        json.dumps(
            {
                "case": name,
                "version": version(
                    "langgraph" if name == "langgraph" else "mlflow-skinny"
                ),
                "phases": phases,
                "seconds": round(time.perf_counter() - start, 4),
                "largest_child_rss_bytes_darwin": resource.getrusage(
                    resource.RUSAGE_CHILDREN
                ).ru_maxrss,
            }
        )
    )


if __name__ == "__main__":
    main()
