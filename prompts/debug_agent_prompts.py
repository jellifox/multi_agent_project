"""
Debug_Agent's prompt templates: targeted retry after structured-output validation fails.

Design decision: why not just say "wrong format, try again" generically?
- project_spec.md Step 3 explicitly requires splicing the specific
  missing/invalid field names from the Pydantic ValidationError into the
  next round's prompt. An LLM given "the summary field is missing" fixes it
  in one shot far more reliably than one given "something's wrong with your
  output," which significantly cuts down the number of retry rounds.
"""

SYSTEM_PROMPT = """You are a JSON format correction assistant. The previous output failed schema validation.
Fix only the reported issues, keep everything else unchanged, and still output pure JSON with no explanatory text."""

USER_PROMPT_TEMPLATE = """Previous raw output:
```
{raw_output}
```

Reason validation failed:
{reason}

Missing or invalid fields: {missing_fields}

Output the corrected, complete JSON (all four fields — summary / parameters / returns / raises — must be present)."""


def build_prompts(raw_output: str, reason: str, missing_fields: list[str]) -> tuple[str, str]:
    user_prompt = USER_PROMPT_TEMPLATE.format(
        raw_output=raw_output,
        reason=reason,
        missing_fields=", ".join(missing_fields) if missing_fields else "(unknown, check against the full schema)",
    )
    return SYSTEM_PROMPT, user_prompt
