"""
Context_Agent currently does not call the LLM.

Design decision: why is this file basically empty?
- "which files changed" and "which functions fall within the changed
  line-number ranges" are both deterministic problems that can be computed
  precisely with git diff + tree-sitter start/end lines (project_spec.md
  Step 4); bringing in an LLM would only add unnecessary uncertainty and
  latency. This file is kept around just to keep the directory structure
  consistent with the other three agents — if a soft judgment call like
  "use an LLM to summarize why a change matters" is ever needed, the
  extension point is already here.
"""

SYSTEM_PROMPT = ""
USER_PROMPT_TEMPLATE = ""
