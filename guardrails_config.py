"""
Global guardrail configuration: every "cap"-style constant lives in this one file.

Design decision: why a standalone top-level file instead of scattering these across each agent?
- These numbers (loop caps, retry caps, model name) are the last line of defense
  against the system "running away" (infinite loops, infinite retries, an
  accidental model swap causing behavior drift). Keeping them in one place
  makes the system's boundaries visible at a glance during review, and
  changing them doesn't require hunting through the whole repo.
"""

# --- LLM call parameters: hardcoded to a single Anthropic provider, see workflow_tools/llm_client.py ---
LLM_MODEL = "claude-sonnet-4-6"
LLM_MAX_TOKENS = 4096
LLM_TEMPERATURE = 0.2  # Documentation generation needs to be stable/reproducible, not highly creative

# --- Generator-Reflector loop cap (project_spec.md Step 1) ---
# If it still doesn't pass after this many rounds, accept the best draft so far instead of looping forever.
MAX_REFLECT_ROUNDS = 3

# --- Structured-output validation retry cap (project_spec.md Step 3) ---
# Beyond this, record the failure and skip this function rather than blocking the whole batch.
MAX_VALIDATION_ATTEMPTS = 2

# --- Max character count for a single function's source ---
# Guards against an occasional huge function (generated code, overlong tests) blowing up the prompt;
# beyond this, Code_Agent truncates it and notes in the doc "function too long, signature only".
MAX_FUNCTION_SOURCE_CHARS = 6000

# --- Max number of functions processed in a single batch run ---
# Guards against a mistake (e.g. a wrong base_ref making "the whole repo" look changed)
# triggering a flood of LLM calls; beyond this, the orchestrator errors out early so the user can confirm.
MAX_FUNCTIONS_PER_RUN = 200
