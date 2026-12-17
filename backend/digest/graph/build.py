"""The M1 graph: curator -> split -> simplifier <-> grader -> finalize (SPEC section 5).

Fidelity checker, translator, annotation and speech are added in M2.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from digest.graph.deps import Deps
from digest.graph.nodes.curator import curator
from digest.graph.nodes.finalize import finalize
from digest.graph.nodes.grader import grader
from digest.graph.nodes.simplifier import simplifier
from digest.graph.nodes.split import split
from digest.graph.state import LessonState

NodeFn = Callable[[LessonState, Deps], dict]


def _traced(name: str, fn: NodeFn, deps: Deps) -> Callable[[LessonState], dict]:
    @functools.wraps(fn)
    def node(state: LessonState) -> dict:
        with deps.tracer.span(
            name=name,
            trace=deps.trace,
            input={"drafts": len(state.get("drafts", [])), "part_index": state.get("part_index")},
        ) as span:
            update = fn(state, deps)
            span.update(output=_summary(update))
            return update

    return node


def _summary(update: dict) -> dict:
    """Small, readable span output: the newest draft or report rather than the whole state."""
    out: dict = {}
    if "drafts" in update:
        out["draft"] = update["drafts"][-1]
    if "grade_reports" in update:
        out["grade_report"] = update["grade_reports"][-1]
    if "result" in update:
        out["result"] = update["result"]
    for key in ("catalog_item_id", "curator_reason", "parts_total", "part_index"):
        if key in update:
            out[key] = update[key]
    return out


def route_after_split(state: LessonState) -> str:
    """Skip adaptation for N1 and for licences that forbid it.

    Args:
        state: Graph state.

    Returns:
        Name of the next node.
    """
    licence = state["article"]["licence"]
    if not licence["allow_adapt"]:
        return "finalize"  # packaged unmodified
    if state["target_level"] == "N1":
        return "finalize"  # no adaptation at N1; glossary and notes come with the translator (M2)
    return "simplifier"


def route_after_grader(max_drafts: int) -> Callable[[LessonState], str]:
    """Build the router that decides between another draft and finalize.

    Args:
        max_drafts: Draft limit.

    Returns:
        The routing function.
    """

    def route(state: LessonState) -> str:
        if state["grade_reports"][-1]["passed"]:
            return "finalize"
        if len(state["drafts"]) >= max_drafts:
            return "finalize"  # publish the easiest draft, labelled harder than requested
        return "simplifier"

    return route


def build_graph(deps: Deps, checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph:
    """Wire and compile the graph.

    Args:
        deps: Node dependencies.
        checkpointer: Where to save state between nodes.

    Returns:
        The compiled graph.
    """
    g = StateGraph(LessonState)
    for name, fn in (
        ("curator", curator),
        ("split", split),
        ("simplifier", simplifier),
        ("grader", grader),
        ("finalize", finalize),
    ):
        g.add_node(name, _traced(name, fn, deps))
    g.add_edge(START, "curator")
    g.add_edge("curator", "split")
    g.add_conditional_edges("split", route_after_split, ["simplifier", "finalize"])
    g.add_edge("simplifier", "grader")
    g.add_conditional_edges(
        "grader", route_after_grader(deps.settings.max_drafts), ["simplifier", "finalize"]
    )
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)
