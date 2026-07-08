"""
Code_Agent's prompt templates: handles "generating" the documentation draft.

Design decision: why put the prompt in its own file instead of inline in agent.py?
- Prompt text tends to iterate constantly with real-world use (wording,
  examples, edge-case notes), on a completely different cadence from
  control-flow code changes. Keeping them separate means editing a prompt
  never touches the agent's logic code, and it's easier to tell from a diff
  whether "this change is a behavior change or a wording change." In a real
  production system this one file often balloons to tens of thousands of
  words (lots of few-shot examples, style guides, edge cases) — this is the
  minimal working version.
"""

SYSTEM_PROMPT = """You are a senior Python engineer responsible for writing concise, accurate function-level documentation for an internal codebase.
Output must be pure JSON with the fields summary / parameters / returns / raises, and nothing else outside the JSON.
Do not invent behavior that isn't in the function body; if the signature and call information aren't enough to determine a detail, say "unknown" rather than guessing."""

USER_PROMPT_TEMPLATE = """Below is the structured info for a function (extracted via tree-sitter, not the raw whole file):

```json
{function_info_json}
```

Generate the documentation; all four fields are required:
- summary: 1-3 sentences on what this function does and why it exists
- parameters: an explanation of each parameter; if there are none, write "None"
- returns: an explanation of the return value; if there is none, write "No return value"
- raises: possible exceptions/failure cases; if none are known, write "No known exceptions"
{feedback_section}"""

FEEDBACK_SECTION_TEMPLATE = """
The documentation generated in the previous round did not pass review. Review feedback below — please revise accordingly:
{suggestions}
"""


def build_prompts(function_info_json: str, suggestions: str | None = None) -> tuple[str, str]:
    """Assemble (system_prompt, user_prompt).

    A non-empty suggestions means this is a "regenerate with Reviewer
    feedback" round (the generate <-> reflect loop edge in project_spec.md
    Step 1).
    """
    feedback_section = FEEDBACK_SECTION_TEMPLATE.format(suggestions=suggestions) if suggestions else ""
    user_prompt = USER_PROMPT_TEMPLATE.format(
        function_info_json=function_info_json,
        feedback_section=feedback_section,
    )
    return SYSTEM_PROMPT, user_prompt
