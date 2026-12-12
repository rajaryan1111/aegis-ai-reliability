"""Run the optional orchestration comparison only inside the disposable database tests."""

import pytest
from graph_profile import test_graph_restarts_and_reports_one_abstention as _restart

from aegis import offline_graph
from aegis.offline_graph import Node, State


def _langgraph_drive(
    load: Node, read: Node, registry: Node, validate: Node, finish: Node
) -> None:
    from langgraph.graph import END, START, StateGraph
    from langsmith import tracing_context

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


def test_isolated_graph_restart(db_roles, tmp_path, monkeypatch: pytest.MonkeyPatch):
    import sys
    from importlib import import_module

    assert "orjson" not in sys.modules, "block early binding before quarantine"
    orjson = import_module("orjson")
    native = import_module("orjson.orjson")

    calls = []

    def deny(*args, **kwargs):
        calls.append(True)
        raise AssertionError("orjson is quarantined")

    for name in ("loads", "dumps"):
        monkeypatch.setattr(orjson, name, deny)
        monkeypatch.setattr(native, name, deny)
    monkeypatch.setattr(offline_graph, "_drive", _langgraph_drive)
    _restart(db_roles, tmp_path)
    assert not calls
