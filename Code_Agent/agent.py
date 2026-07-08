"""
Code_Agent: the "generate" side of the Generator-Reflector loop (project_spec.md Step 1 & 2).

Scope: only responsible for "generate a documentation draft from structured
function info + optional review feedback." Not responsible for judging
whether the draft is good (Reviewer_Agent's job), nor for fixing format
errors (Debug_Agent's job) — this boundary lets the three agents be tested
and replaced independently.
"""
from __future__ import annotations

import json

from pydantic import ValidationError

from prompts.loader import code_agent_prompt
from workflow_State.schemas import DocOutput
from workflow_State.state import DocGenState
from workflow_tools.llm_client import call_llm


def generate_node(state: DocGenState) -> DocGenState:
    """LangGraph node: calls the LLM to generate (or regenerate based on feedback) a documentation draft.

    Does not retry here on validation failure — only records the details
    (raw output + failure reason) and lets the graph's conditional edge
    route to Debug_Agent, keeping this node's responsibility singular.
    """
    suggestions = state.review.suggestions if (state.review and not state.review.approved) else None

    function_info_json = state.function_info.model_dump_json(indent=2)
    system_prompt, user_prompt = code_agent_prompt(function_info_json, suggestions)
    raw_output = call_llm(system_prompt, user_prompt)

    doc_draft, debug_info = _try_parse(raw_output)

    return state.model_copy(
        update={
            "doc_draft": doc_draft,
            "debug_info": debug_info,
            "last_raw_output": raw_output,
            "reflect_round": state.reflect_round + (1 if suggestions is not None else 0),
        }
    )


def _try_parse(raw_output: str):
    """Try to parse the LLM output as DocOutput; return (None, DebugRetryInfo) on failure."""
    from workflow_State.schemas import DebugRetryInfo

    try:
        data = json.loads(_strip_code_fence(raw_output))
        return DocOutput.model_validate(data), None
    except (json.JSONDecodeError, ValidationError) as exc:
        missing_fields = _missing_fields_from_error(exc)
        return None, DebugRetryInfo(missing_fields=missing_fields, reason=str(exc), attempt=0)


def _missing_fields_from_error(exc: Exception) -> list[str]:
    if isinstance(exc, ValidationError):
        return [".".join(str(p) for p in err["loc"]) for err in exc.errors()]
    return []


def _strip_code_fence(text: str) -> str:
    """The LLM sometimes wraps JSON in ```json ... ``` — strip the fence before parsing."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        lines = lines[1:] if lines[0].startswith("```") else lines
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        return "\n".join(lines)
    return stripped
