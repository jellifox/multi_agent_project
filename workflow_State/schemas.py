"""
Shared data contracts (Pydantic v2).

Design decision: why Pydantic instead of dataclass/TypedDict?
- FunctionInfo is the "denoised" product of tree-sitter parsing and must
  have a clean schema before it's fed to the LLM;
- DocOutput is the LLM's structured output, which needs schema validation
  plus the ability to get the specific missing fields on failure (see
  Debug_Agent).
- Both need to be passed between multiple agents, and Pydantic's built-in
  (de)serialization makes cross-process/cross-node handoff much easier.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class FunctionInfo(BaseModel):
    """Structured info for a single function/method, as parsed out by tree-sitter.

    Only the fields actually needed for doc generation are kept, not a full
    AST dump — this is the core mechanism behind project_spec.md Step 2's
    "reduce irrelevant tokens" requirement.
    """

    name: str
    file_path: str
    start_line: int
    end_line: int
    parameters: list[str] = Field(default_factory=list)
    return_type: str | None = None
    calls: list[str] = Field(default_factory=list, description="Names of other functions/methods called within the function body")
    docstring: str | None = Field(default=None, description="Existing docstring (if any), for the LLM to reference for style")
    source: str = Field(description="The function's raw source code — still needs to be shown to the LLM, but just this snippet, not the whole file")

    @property
    def qualified_id(self) -> str:
        """file_path + function name + start line, used as the key for incremental diffing/reuse caching."""
        return f"{self.file_path}::{self.name}:{self.start_line}"


class DocOutput(BaseModel):
    """Schema for the LLM's generated documentation output.

    The four fields correspond to project_spec.md Step 3's requirements:
    summary / parameters / return value / exceptions. Fields are plain str
    rather than nested structures because the Markdown doc ultimately
    renders as text — over-nesting would only make it easier for the LLM
    to produce malformed output.
    """

    summary: str = Field(description="1-3 sentences summarizing what this function does and why it exists")
    parameters: str = Field(description="Explanation of each parameter; write \"None\" if the function takes no parameters")
    returns: str = Field(description="Explanation of the return value; write \"No return value\" if there is none")
    raises: str = Field(description="Possible exceptions/failure cases; write \"No known exceptions\" if there are none")


class ReviewResult(BaseModel):
    """Reviewer_Agent's output: pass/fail + improvement suggestions.

    When approved=False, suggestions must be non-empty — otherwise the
    generate loop has nothing to work with for "regenerate with feedback",
    which is key to the Step 1 loop actually converging.
    """

    approved: bool
    suggestions: str = Field(default="", description="Specific improvement suggestions when not approved; can be empty when approved")


class DebugRetryInfo(BaseModel):
    """Debug_Agent's record of a single structured-output validation failure.

    Only stores "which fields are missing/why validation failed", not the
    full exception traceback — the next prompt round only needs to know
    what to fix; the stack trace is meaningless to the LLM.
    """

    missing_fields: list[str] = Field(default_factory=list)
    reason: str = ""
    attempt: int = 0
