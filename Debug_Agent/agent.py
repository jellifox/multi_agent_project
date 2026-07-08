"""
Debug_Agent: the targeted-fix loop after structured-output validation fails (project_spec.md Step 3).

Scope: only invoked when Code_Agent's output fails Pydantic validation.
Takes the specific missing/invalid fields and splices them into the
prompt so the LLM fixes only that part, rather than "regenerating from
scratch" — this converges faster and avoids breaking fields that were
already correct.
"""
from __future__ import annotations

import json

from pydantic import ValidationError

from guardrails_config import MAX_VALIDATION_ATTEMPTS
from prompts.loader import debug_agent_prompt
from workflow_State.schemas import DebugRetryInfo, DocOutput
from workflow_State.state import DocGenState
from workflow_tools.llm_client import call_llm


def debug_node(state: DocGenState) -> DocGenState:
    """LangGraph node: requests a fix targeted at the specific reason the last validation failed."""
    assert state.debug_info is not None, "debug_node should never be called without validation-failure info"

    attempt = state.debug_info.attempt + 1
    system_prompt, user_prompt = debug_agent_prompt(
        raw_output=state.last_raw_output,
        reason=state.debug_info.reason,
        missing_fields=state.debug_info.missing_fields,
    )
    raw_output = call_llm(system_prompt, user_prompt)

    doc_draft, new_debug_info = _try_parse(raw_output, attempt)

    return state.model_copy(
        update={
            "doc_draft": doc_draft,
            "debug_info": new_debug_info,
            "last_raw_output": raw_output,
            "validation_attempt": attempt,
        }
    )


def should_give_up(state: DocGenState) -> bool:
    """Conditional-edge check: has the retry budget been used up, so this function should be abandoned?"""
    return state.doc_draft is None and state.validation_attempt >= MAX_VALIDATION_ATTEMPTS


def _try_parse(raw_output: str, attempt: int):
    try:
        text = raw_output.strip()
        if text.startswith("```"):
            text = "\n".join(line for line in text.splitlines() if not line.strip().startswith("```"))
        data = json.loads(text)
        return DocOutput.model_validate(data), None
    except (json.JSONDecodeError, ValidationError) as exc:
        missing_fields = [".".join(str(p) for p in err["loc"]) for err in exc.errors()] if isinstance(exc, ValidationError) else []
        return None, DebugRetryInfo(missing_fields=missing_fields, reason=str(exc), attempt=attempt)
