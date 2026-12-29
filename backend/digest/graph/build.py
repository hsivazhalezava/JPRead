"""The graph (docs/areas/pipeline.md):

curator -> content_check -> split -> simplifier -> guardrail -> grader -> fidelity -> translator
-> annotate -> speech -> finalize. content_check sends a text with a topic the learner leaves out
back to the curator. Guardrail, grader and fidelity send a draft back to the simplifier, and reject
ends a run in which no draft is faithful to the source.

A remake of a saved lesson starts after split, with the source part of that lesson.

Tadoku books may not be changed, so they have a path of their own: pick_book -> package.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from digest.grading.levels import UNADAPTED_LEVEL
from digest.graph.deps import Deps
from digest.graph.nodes.annotate import annotate
from digest.graph.nodes.book import package, pick_book
from digest.graph.nodes.content_check import content_check
from digest.graph.nodes.curator import curator
from digest.graph.nodes.fidelity import candidates, fidelity, ready_for_fidelity
from digest.graph.nodes.finalize import finalize, reject
from digest.graph.nodes.grader import grader
from digest.graph.nodes.guardrail import guardrail
from digest.graph.nodes.simplifier import simplifier
from digest.graph.nodes.speech import speech
from digest.graph.nodes.split import split
from digest.graph.nodes.translator import translator
from digest.graph.state import LessonState
from digest.models import Source

NodeFn = Callable[[LessonState, Deps], dict]


def _traced(name: str, fn: NodeFn, deps: Deps) -> Callable[[LessonState], dict]:
    @functools.wraps(fn)
    def node(state: LessonState) -> dict:
        with deps.tracer.span(
            name=name,
            trace=deps.trace,
            input={"drafts": len(state.get("drafts", [])), "part_index": state.get("part_index")},
        ) as span:
            deps.on_node(name, "started")
            update = fn(state, deps)
            span.update(output=_summary(update))
            deps.on_node(name, "done")
            return update

    return node


# State lists that grow with each draft, and the name their newest entry gets in a span.
_NEWEST = {
    "drafts": "draft",
    "fact_reports": "fact_report",
    "grade_reports": "grade_report",
    "fidelity_reports": "fidelity_report",
}
_WHOLE = (
    "result",
    "catalog_item_id",
    "curator_reason",
    "left_out",
    "parts_total",
    "part_index",
    "translation",
    "glossary",
)


def _summary(update: dict) -> dict:
    """Small, readable span output: the newest draft or report rather than the whole state."""
    out = {name: update[key][-1] for key, name in _NEWEST.items() if key in update}
    return out | {key: update[key] for key in _WHOLE if key in update}


def route_source(state: LessonState) -> str:
    """Keep Tadoku books away from every step that reads or changes text, and start a remake after
    split, because its text is chosen already.

    Args:
        state: Graph state.

    Returns:
        Name of the first node.
    """
    if state.get("remake"):
        return route_after_split(state)
    return "pick_book" if state["source"] == Source.TADOKU else "curator"


def route_after_content_check(state: LessonState) -> str:
    """Pick another text if this one is left out.

    Args:
        state: Graph state.

    Returns:
        Name of the next node.
    """
    return "curator" if state["left_out"] else "split"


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
    if state["target_level"] == UNADAPTED_LEVEL:
        return "translator"  # no adaptation at N1
    return "simplifier"


def _after_last_draft(state: LessonState) -> str:
    # No drafts left to write, but an earlier one may be faithful (D21).
    return "fidelity" if candidates(state) else "reject"


def route_after_grader(max_drafts: int) -> Callable[[LessonState], str]:
    """Build the router that decides between another draft and the fidelity check.

    Args:
        max_drafts: Draft limit.

    Returns:
        The routing function.
    """

    def route(state: LessonState) -> str:
        if ready_for_fidelity(state):
            return "fidelity"
        if len(state["drafts"]) < max_drafts:
            return "simplifier"
        return _after_last_draft(state)

    return route


def route_after_fidelity(max_drafts: int) -> Callable[[LessonState], str]:
    """Build the router that decides what happens after a fidelity check.

    Args:
        max_drafts: Draft limit.

    Returns:
        The routing function.
    """

    def route(state: LessonState) -> str:
        if state["fidelity_reports"][-1]["passed"]:
            return "translator"
        if len(state["drafts"]) < max_drafts:
            return "simplifier"
        return _after_last_draft(state)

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
        ("pick_book", pick_book),
        ("package", package),
        ("curator", curator),
        ("content_check", content_check),
        ("split", split),
        ("simplifier", simplifier),
        ("guardrail", guardrail),
        ("grader", grader),
        ("fidelity", fidelity),
        ("translator", translator),
        ("annotate", annotate),
        ("speech", speech),
        ("reject", reject),
        ("finalize", finalize),
    ):
        g.add_node(name, _traced(name, fn, deps))
    after_split = ["simplifier", "translator", "finalize"]
    g.add_conditional_edges(START, route_source, ["curator", "pick_book", *after_split])
    g.add_edge("pick_book", "package")
    g.add_edge("package", END)
    g.add_edge("curator", "content_check")
    g.add_conditional_edges("content_check", route_after_content_check, ["curator", "split"])
    g.add_conditional_edges("split", route_after_split, after_split)
    g.add_edge("simplifier", "guardrail")
    g.add_edge("guardrail", "grader")
    g.add_conditional_edges(
        "grader",
        route_after_grader(deps.settings.max_drafts),
        ["simplifier", "fidelity", "reject"],
    )
    g.add_conditional_edges(
        "fidelity",
        route_after_fidelity(deps.settings.max_drafts),
        ["simplifier", "fidelity", "translator", "reject"],
    )
    g.add_edge("translator", "annotate")
    g.add_edge("annotate", "speech")
    g.add_edge("speech", "finalize")
    g.add_edge("reject", END)
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)
