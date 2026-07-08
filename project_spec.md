# Project Build Prompt: Multi-Agent Code Documentation Generation System


---

## My background (for calibrating code style and depth of explanation)

I'm a software engineer whose primary stack is Swift/iOS native development and backend engineering; I don't use Python much but I pick things up quickly. This is a project I'm preparing to genuinely walk through in technical interviews — **not to show off, but to solidly understand why every component exists**. Please:
- Lean toward simple, direct code style; don't introduce unnecessary abstraction layers
- For every key design decision, explain "why it's done this way" in 1-2 sentences in the code comments — not just "what it does"
- Prefer the standard library and mainstream, mature libraries; avoid obscure dependencies just to look impressive

- Output the walkthrough to a single standalone document

---

## Project goal

Build a **multi-agent code documentation generation system**: given a Python codebase (or a single module) as input, the system automatically analyzes the code structure and generates well-formed Markdown documentation, while also:

1. Automatically iterating to improve documentation quality via a Generator-Reflector loop
2. Processing incrementally based on git diff, only regenerating parts with substantive changes rather than rerunning everything
3. Being able to resume from where it left off after an interruption, instead of starting over
4. Structurally validating LLM output, with automatic retry/correction when the format is wrong

---

## Tech stack (explicitly specified — do not improvise substitutions)

- **Language**: Python 3.11+
- **Agent orchestration**: LangGraph (latest stable version, state defined with Pydantic BaseModel, not TypedDict)
- **Code parsing**: Tree-sitter (`tree-sitter-python` bindings), for extracting function/class signatures and dependency relationships
- **Structured output validation**: Pydantic v2, paired with a retry mechanism
- **State persistence**: start with LangGraph's built-in SqliteSaver for local checkpointing; no need for Postgres
- **LLM calls**: via the Anthropic API (using the `claude-sonnet-4-6` model); don't integrate multiple providers, keep it simple
- **Change detection**: Python's built-in `subprocess` calling `git diff`; no extra git library needed

---

## Core architecture: build step by step in the following order, each step should run independently

### Step 1: Minimal closed loop (no "production-grade" capabilities involved)
First build the simplest possible two-node graph:
- `generate_node`: reads a function's source text, calls the LLM directly to generate a piece of documentation
- `reflect_node`: feeds the generated documentation into another LLM call, which returns "pass/fail" + "improvement suggestions"
- Use a simple conditional edge: end if it passes; if not, go back to generate and regenerate (with the improvement suggestions attached), up to 3 loops

**Get this step working first — don't write all the later features in one go.**

### Step 2: Add structured parsing (Tree-sitter)
- Don't dump a whole file's raw code to the LLM
- Use Tree-sitter to parse out: function name, parameter list, return-type annotation (if any), which other functions/classes are called within the function body
- Convert this into a simple JSON structure before feeding it to the LLM, to reduce context noise
- Please explain clearly: exactly how much irrelevant token count this step cuts (you can compare input length between "dump raw source" and "dump structured JSON")

### Step 3: Structured output + retry
- Use Pydantic to define the documentation output schema (e.g. it must include: a summary, parameter descriptions, return-value description, exception cases)
- When LLM output fails validation, catch the `ValidationError`, and splice the specific missing-field info into the next round's prompt, rather than generically saying "wrong format, try again"
- Retry at most 2 times; beyond that, record the failure and skip — don't retry forever

### Step 4: Incremental processing via git diff
- Given two commits (or the working directory and the last recorded commit) as input, run `git diff --name-only` to find changed files
- For each changed file, further pin down exactly which functions were changed (a simple line-range intersection with Tree-sitter's function start/end lines is fine — no need for complex semantic analysis)
- Only regenerate documentation for changed functions; reuse existing results for the rest

### Step 5: Resume from checkpoint
- Use LangGraph's checkpointer, with thread_id distinguished by repo path + branch name
- Write a simple test: simulate an interruption partway through (e.g. manually raise an exception), rerun with the same thread_id, and verify it resumes from the interruption point instead of re-running the parts that already completed

---

## Things explicitly NOT to do (avoid over-engineering)

- Don't introduce an abstraction layer for multiple LLM providers — just hardcode the Anthropic API
- Don't do anything related to distributed deployment (no Docker, no K8s needed)
- Don't implement a fancy dedup mechanism like "semantic hashing" yourself — the simplest "has the file content hash changed" is enough; we can upgrade later if it's not enough
- Don't write unit tests covering every branch right from the start — get the main flow working first, and I'll tell you what to test next
- Don't let the fields in state grow beyond what's necessary — every field added must be able to explain what problem it solves

---

## Delivery requirements

1. After finishing each step, show me a minimal working example and its output first; I'll confirm before you move to the next step
2. Add comments at reasonable places in the code, but don't overdo it — focus comments on "design decisions" rather than "what this line of code does"
3. At the end, give me a short README explaining the whole system's data flow (a text-based flow diagram is enough, no need for a drawing tool)
4. If there's a simpler alternative for some technical choice, raise it and discuss it with me first — don't default to the more complex option
