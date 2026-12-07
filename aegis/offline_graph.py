"""A bounded deterministic investigation. PostgreSQL owns its durable checkpoints."""

from pathlib import Path
from typing import TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from aegis.investigation import Investigation
from aegis.store import ScopeDenied
from aegis.verification import verify_checkpoint


class State(TypedDict, total=False):
    stage: str
    observation: str


def investigate(worker: Investigation, run_id: UUID, root: Path) -> dict:
    def load(state: State) -> State:
        status = worker.status(run_id)
        if status is None:
            raise ScopeDenied("scope_denied")
        if worker.report(run_id):
            return {"stage": "done"}
        return {"stage": status["state"]}

    def read(state: State) -> State:
        fence = worker.reserve(run_id)
        if fence is not None:
            worker.complete_read(run_id, fence)
        return load({})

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
            "expired": END,
            "budget_exhausted": END,
            "done": END,
        },
    )
    graph.add_conditional_edges(
        "read",
        lambda s: "validate" if s["stage"] == "observed" else END,
        {"validate": "validate", END: END},
    )
    graph.add_edge("validate", "finish")
    graph.add_edge("finish", END)
    with tracing_context(enabled=False):
        graph.compile().invoke({}, {"recursion_limit": 6})
    published = worker.report(run_id)
    status = worker.status(run_id)
    if status is None:
        raise ScopeDenied("scope_denied")
    if published is not None:
        # Revalidate before showing a historical positive on a later delivery.
        if published["observation"] == "supported":
            published["observation"] = verify_checkpoint(
                worker, run_id, status["evidence"], root
            ).decision
        return published
    return {"run_id": run_id, "state": status["state"]}
