"""
LangGraph graph state definition.

Design decision: why a Pydantic BaseModel instead of TypedDict?
- project_spec.md requires it explicitly; the practical benefit is that
  every field gets type validation and defaults, which surfaces "a node
  forgot to fill in some field" earlier than TypedDict would.

Design decision: why so few fields?
- Every added field must be able to justify what problem it solves (per
  spec). Only the minimal set actually needed for handoff between the four
  agents is kept here, to keep state from turning into a catch-all bucket.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from workflow_State.schemas import DebugRetryInfo, DocOutput, FunctionInfo, ReviewResult

# The single source of truth for loop caps lives in guardrails_config.py;
# re-exporting here is just so state-related code can reference them nearby
# without repeating the import path everywhere.
from guardrails_config import MAX_REFLECT_ROUNDS, MAX_VALIDATION_ATTEMPTS  # noqa: F401


class DocGenState(BaseModel):
    """The full state of a single function's journey from "pending doc" to "finalized doc".

    Each orchestrator run maintains one such state per changed function
    (see the per-function subgraph invocation in orchestrator/run.py).
    """

    # --- Input: produced by Context_Agent, read-only for later nodes ---
    function_info: FunctionInfo

    # --- Produced by Code_Agent: the doc draft generated in the current round ---
    doc_draft: DocOutput | None = None

    # --- Produced by Reviewer_Agent: the quality review result ---
    review: ReviewResult | None = None

    # --- Produced by Debug_Agent: details captured when structured-output validation fails ---
    debug_info: DebugRetryInfo | None = None
    last_raw_output: str = Field(default="", description="Raw LLM output when validation failed, for Debug_Agent's targeted fix")

    # --- Loop control: the two kinds of loops each count independently, without affecting each other ---
    reflect_round: int = Field(default=0, description="Number of Generator-Reflector loop rounds completed so far")
    validation_attempt: int = Field(default=0, description="Number of structured-output validation retry attempts")

    # --- Final output ---
    final_markdown: str | None = None
    failed: bool = Field(default=False, description="Marked failed and skipped once the retry cap is exceeded, instead of retrying forever")
    failure_reason: str = ""
