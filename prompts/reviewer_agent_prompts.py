"""
Reviewer_Agent's prompt templates: handles "reflection" — judging whether the draft is good enough.

Design decision: why have Reviewer output structured JSON too?
- Just like Code_Agent, Reviewer's output (approved + suggestions) is
  consumed directly by code to decide "end the loop or go back to
  generate." Free-form text would make the conditional-edge logic fragile
  (having to guess "passed or not" via regex/keywords).
"""

SYSTEM_PROMPT = """You are a strict code documentation reviewer. You will be given a function's structured info and a documentation draft written for it.
Judge whether the documentation passes review, and output pure JSON only: {"approved": bool, "suggestions": str}.
Passing criteria: all four fields are present, consistent with the function's actual signature/calls, no invented behavior, and concise wording.
If it fails, suggestions must give specific, actionable changes — not a vague "not good enough"."""

USER_PROMPT_TEMPLATE = """Function structured info:
```json
{function_info_json}
```

Documentation draft under review:
```json
{doc_draft_json}
```

Judge whether it passes and return the structured result."""


def build_prompts(function_info_json: str, doc_draft_json: str) -> tuple[str, str]:
    user_prompt = USER_PROMPT_TEMPLATE.format(
        function_info_json=function_info_json,
        doc_draft_json=doc_draft_json,
    )
    return SYSTEM_PROMPT, user_prompt
