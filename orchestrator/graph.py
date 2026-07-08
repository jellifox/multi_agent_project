"""
orchestrator: wires Code_Agent / Debug_Agent / Reviewer_Agent together into a single LangGraph graph.

Graph structure (lifecycle of a single function; merges project_spec.md Step 1 + Step 3):

    START -> generate -> [validation passed?] -> review -> [review passed?] -> finalize -> END
                |no                                  |no (and round cap not reached)
                v                                    v
              debug  <---------------------------- (back to generate, regenerate)
                |
          [not fixed yet & retry cap not reached] -> another round of itself
                |
          [fixed] -> review
                |
          [retry cap reached, still not fixed] -> finalize (marked failed)

Design decision: why are generate/debug/review three separate nodes instead of one big function?
- Each node maps to an independent agent module, making it easy to test and
  swap prompts individually; it also lets the graph visualization
  (workflow_State/visualize.py) directly reflect the real responsibility
  boundaries.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from Code_Agent.agent import generate_node
from Debug_Agent.agent import debug_node, should_give_up
from guardrails_config import MAX_REFLECT_ROUNDS
from Reviewer_Agent.agent import review_node
from workflow_State.state import DocGenState


def _route_after_generate(state: DocGenState) -> str:
    return "review" if state.doc_draft is not None else "debug"


def _route_after_debug(state: DocGenState) -> str:
    if state.doc_draft is not None:
        return "review"
    if should_give_up(state):
        return "finalize"
    return "debug"  # Self-loop until fixed or the retry budget is used up


def _route_after_review(state: DocGenState) -> str:
    if state.review is not None and state.review.approved:
        return "finalize"
    if state.reflect_round >= MAX_REFLECT_ROUNDS:
        return "finalize"  # Round cap reached; accept the best draft so far instead of looping forever
    return "generate"


def _finalize_node(state: DocGenState) -> DocGenState:
    """The graph's terminal node: renders doc_draft to Markdown, or records the reason on outright failure."""
    if state.doc_draft is not None:
        markdown = _render_markdown(state)
        return state.model_copy(update={"final_markdown": markdown})

    reason = state.debug_info.reason if state.debug_info else "Unknown reason: structured output never passed validation"
    return state.model_copy(update={"failed": True, "failure_reason": reason})


def _render_markdown(state: DocGenState) -> str:
    doc = state.doc_draft
    func = state.function_info
    return (
        f"### `{func.name}`\n\n"
        f"**Summary**: {doc.summary}\n\n"
        f"**Parameters**: {doc.parameters}\n\n"
        f"**Returns**: {doc.returns}\n\n"
        f"**Raises**: {doc.raises}\n"
    )


def build_graph(checkpointer=None):
    """Build and compile the single-function documentation-generation graph.

    Passing checkpointer=None still lets the graph run (e.g. in unit
    tests), just without resume-from-checkpoint support; the real batch run
    in orchestrator/run.py passes in a SqliteSaver (see
    workflow_State/memory.py).
    """
    graph = StateGraph(DocGenState)

    graph.add_node("generate", generate_node)
    graph.add_node("debug", debug_node)
    graph.add_node("review", review_node)
    graph.add_node("finalize", _finalize_node)

    graph.set_entry_point("generate")
    graph.add_conditional_edges("generate", _route_after_generate, {"review": "review", "debug": "debug"})
    graph.add_conditional_edges(
        "debug", _route_after_debug, {"review": "review", "debug": "debug", "finalize": "finalize"}
    )
    graph.add_conditional_edges(
        "review", _route_after_review, {"finalize": "finalize", "generate": "generate"}
    )
    graph.add_edge("finalize", END)

    return graph.compile(checkpointer=checkpointer)
