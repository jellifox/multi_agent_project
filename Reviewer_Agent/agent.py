"""
Reviewer_Agent: the "reflect" side of the Generator-Reflector loop (project_spec.md Step 1).

Scope: only makes a quality judgment on "a draft that has already passed
structured validation." A draft that fails validation never reaches this
point (intercepted by Debug_Agent), so there's no need to handle format
issues here — the focus is purely on "is the content correct and good
enough."
"""
from __future__ import annotations

import json

from prompts.loader import reviewer_agent_prompt
from workflow_State.schemas import ReviewResult
from workflow_State.state import DocGenState
from workflow_tools.llm_client import call_llm


def review_node(state: DocGenState) -> DocGenState:
    """LangGraph node: reviews the current draft and produces approved + suggestions."""
    assert state.doc_draft is not None, "review_node should never be called while doc_draft is empty"

    function_info_json = state.function_info.model_dump_json(indent=2)
    doc_draft_json = state.doc_draft.model_dump_json(indent=2)
    system_prompt, user_prompt = reviewer_agent_prompt(function_info_json, doc_draft_json)
    raw_output = call_llm(system_prompt, user_prompt)

    review = _parse_review(raw_output)
    return state.model_copy(update={"review": review})


def _parse_review(raw_output: str) -> ReviewResult:
    """On review-result parse failure, conservatively mark it "not approved" rather than crashing the whole pipeline.

    The odds of Reviewer producing malformed output are much lower than
    Code_Agent's (its schema is simpler), so this doesn't route through
    Debug_Agent's full retry flow — a conservative fallback is enough; if
    this does happen, suggestions will say "review failed, please
    regenerate," naturally feeding into the next generate round.
    """
    try:
        text = raw_output.strip()
        if text.startswith("```"):
            text = "\n".join(line for line in text.splitlines() if not line.strip().startswith("```"))
        data = json.loads(text)
        return ReviewResult.model_validate(data)
    except Exception:
        return ReviewResult(approved=False, suggestions="Failed to parse the review result — please regenerate documentation that follows the field requirements more strictly.")
