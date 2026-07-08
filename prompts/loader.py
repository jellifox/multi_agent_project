"""
Prompt loading entry point: each agent imports only from here, never directly from the individual xxx_prompts modules.

Design decision: why this extra layer?
- If some agent's prompt file later moves from "inline strings" to "loaded
  from disk/remote config" (the spec's mention of a "32K prompt file" would,
  in a real system, typically be split into multiple markdown files + version
  control), only this layer needs to change — the call sites in agent.py stay
  the same.
"""
from __future__ import annotations

from prompts import code_agent_prompts, debug_agent_prompts, reviewer_agent_prompts


def code_agent_prompt(function_info_json: str, suggestions: str | None = None) -> tuple[str, str]:
    return code_agent_prompts.build_prompts(function_info_json, suggestions)


def reviewer_agent_prompt(function_info_json: str, doc_draft_json: str) -> tuple[str, str]:
    return reviewer_agent_prompts.build_prompts(function_info_json, doc_draft_json)


def debug_agent_prompt(raw_output: str, reason: str, missing_fields: list[str]) -> tuple[str, str]:
    return debug_agent_prompts.build_prompts(raw_output, reason, missing_fields)
