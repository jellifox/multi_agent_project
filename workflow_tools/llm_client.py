"""
Minimal wrapper around the Anthropic API.

Design decision: why no multi-provider abstraction?
- project_spec.md explicitly requires hardcoding the Anthropic API. Add an
  abstraction layer if/when a provider switch is actually needed — adding
  it now would just be an indirection layer with no real benefit.
"""
from __future__ import annotations

import os

import anthropic

from guardrails_config import LLM_MAX_TOKENS, LLM_MODEL, LLM_TEMPERATURE

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Configure it in your environment before running — "
                "this is the only LLM provider, there is no fallback/mock path."
            )
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def call_llm(system_prompt: str, user_prompt: str) -> str:
    """Make a single call to the Anthropic Messages API and return the plain-text response.

    Only exposes the system/user inputs: every agent's prompt-assembly
    logic lives in prompts/ — this layer's only job is "send the request,
    get the text back".
    """
    client = _get_client()
    response = client.messages.create(
        model=LLM_MODEL,
        max_tokens=LLM_MAX_TOKENS,
        temperature=LLM_TEMPERATURE,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")
