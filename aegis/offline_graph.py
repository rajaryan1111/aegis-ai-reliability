"""A bounded deterministic investigation. PostgreSQL owns its durable checkpoints."""

from datetime import datetime
from pathlib import Path
from time import monotonic
from typing import TypedDict
from uuid import UUID, uuid5

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from aegis.detection import LOOKBACK
from aegis.investigation import Investigation
from aegis.store import ScopeDenied
from aegis.verification import verify_checkpoint


class State(TypedDict, total=False):
    stage: str
    observation: str


def _registry_reads(worker: Investigation, run_id: UUID, root: Path) -> State:
    checkpoint = worker.status(run_id)
    if checkpoint is None:
        raise ScopeDenied("scope_denied")
    incident = checkpoint["incident_id"]
    observation = checkpoint["evidence"]
    cut = datetime.fromisoformat(observation["cutoff"])
    requests = [
        {
            "tool": "read_window",
            "channel": "latency",
            "service_ref": str(uuid5(incident, observation["service"])),
            "start": (cut - LOOKBACK).isoformat(),
            "end": cut.isoformat(),
        },
        {"tool": "find_passages", "query": "latency", "limit": 1},
    ]
    # The only data-dependent request is a scoped passage handle from the search.
    while requests:
        request = requests.pop(0)
        tool = request["tool"]
        started = monotonic()
        receipt = worker.registry_step(run_id, tool)
        if receipt["state"] == "reserved":
            fence = UUID(receipt["fence"])
            try:
                digest, ref = worker.read_with_timeout(
                    incident,
                    request,
                    root,
                    float(receipt["seconds"]) - (monotonic() - started),
                )
            except ScopeDenied:
                raise
            except (ValueError, OSError):
                receipt = worker.registry_step(run_id, tool, fence=fence)
            else:
                receipt = worker.registry_step(
                    run_id,
                    tool,
                    fence=fence,
                    digest=digest,
                    evidence_ref=ref,
                )
        if receipt["state"] == "busy":
            return {"stage": "busy"}
        if receipt["state"] == "unavailable":
            break
        if tool == "find_passages" and receipt["evidence_ref"]:
            requests.append(
                {"tool": "read_evidence", "evidence_ref": receipt["evidence_ref"]}
            )
    return {"stage": "validate"}


def investigate(worker: Investigation, run_id: UUID, root: Path) -> dict:
    scope = worker.registration()

    def load(state: State) -> State:
        status = worker.status(run_id)
        if status is None:
            raise ScopeDenied("scope_denied")
        if worker.report(run_id):
            return {"stage": "done"}
        if status["state"] == "observed" and status["profile"] == "offline-evidence-v2":
            return {"stage": "registry"}
        return {"stage": status["state"]}

    def read(state: State) -> State:
        fence = worker.reserve(run_id)
        if fence is not None:
            worker.complete_read(run_id, fence)
        return load({})

    def registry(state: State) -> State:
        return _registry_reads(worker, run_id, root)

    def validate(state: State) -> State:
        checkpoint = worker.status(run_id)
        if checkpoint is None:
            raise ScopeDenied("scope_denied")
        decision = verify_checkpoint(worker, run_id, checkpoint["evidence"], root)
        return {"observation": decision.decision}

    def finish(state: State) -> State:
        decision = state.get("observation")
        if decision not in ("supported", "abstained"):
            raise ValueError("missing_verification")
        worker.close_report(run_id, decision)
        return {"stage": "done"}

    graph = StateGraph(State)
    for name, node in (
        ("load", load),
        ("read", read),
        ("registry", registry),
        ("validate", validate),
        ("finish", finish),
    ):
        graph.add_node(name, node)
    graph.add_edge(START, "load")
    graph.add_conditional_edges(
        "load",
        lambda s: s["stage"],
        {
            "ready": "read",
            "reading": "read",
            "observed": "validate",
            "registry": "registry",
            "expired": END,
            "budget_exhausted": END,
            "done": END,
        },
    )
    graph.add_conditional_edges(
        "read",
        lambda s: s["stage"],
        {
            "observed": "validate",
            "registry": "registry",
            "reading": END,
            "expired": END,
            "budget_exhausted": END,
            "done": END,
        },
    )
    graph.add_conditional_edges(
        "registry", lambda s: s["stage"], {"validate": "validate", "busy": END}
    )
    graph.add_edge("validate", "finish")
    graph.add_edge("finish", END)
    with tracing_context(enabled=False):
        graph.compile().invoke({}, {"recursion_limit": 8})
    published = worker.report(run_id)
    status = worker.status(run_id)
    if status is None or worker.registration() != scope:
        raise ScopeDenied("scope_denied")
    if published is not None:
        # Revalidate before showing a historical positive on a later delivery.
        observation = published["observation"]
        if observation == "supported":
            observation = verify_checkpoint(
                worker, run_id, status["evidence"], root
            ).decision
        if worker.report(run_id) != published or worker.registration() != scope:
            raise ScopeDenied("scope_denied")
        return {**published, "observation": observation}
    return {"run_id": run_id, "state": status["state"]}
