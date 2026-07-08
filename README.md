# Multi-Agent Code Documentation Generation System

Given a Python repository as input, it automatically analyzes the code structure and generates Markdown documentation for each function,
iteratively improving quality with a Generator-Reflector loop, only regenerating functions that actually changed according to git diff,
and supporting resume-in-place after an interruption. See [project_spec.md](project_spec.md) for the design background.

## Directory structure

```
Code_Agent/          # Generates the documentation draft (Generator)
Context_Agent/        # Decides which functions to process this run: full scan or incremental via git diff
Debug_Agent/          # Targeted fix-retry when structured-output validation fails
Reviewer_Agent/        # Reviews whether the draft passes (Reflector)
orchestrator/          # Wires the four agents above into a graph with LangGraph + the batch-run entry point
workflow_State/        # Pydantic state definitions / state-graph visualization / SqliteSaver resume-from-checkpoint
workflow_tools/        # Tools used by the agents: filesystem, git diff, tree-sitter parsing, LLM calls
prompts/               # All prompt templates managed in one place
guardrails_config.py   # Loop caps / retry caps / model params and other safety guardrails, centralized
server.py              # FastAPI backend, provides an HTTP API for the VS Code extension
vscode-extension/      # Frontend: the VS Code extension
Procfile, railway.json # Configuration for deploying to Railway
main.py                # CLI entry point (the way to invoke it without going through VS Code/HTTP)
```

## Data flow (the full chain of a single `generate` command)

```
1. main.py / server.py receives the request: repo path + base_ref (optional)
        │
        v
2. Context_Agent.find_functions_to_document
   - base_ref empty -> full scan of every .py file in the repo
   - base_ref given  -> git diff --name-only to find changed files
                      -> git diff -U0 to get the changed line-number ranges
                      -> tree-sitter parses each file's function start/end lines
                      -> takes functions whose line ranges intersect the diff; the rest reuse old results
        │  (produces a list of FunctionInfo; each function is already structured
        │   JSON of "name/parameters/return type/calls/source snippet", not the whole source file)
        v
3. For each FunctionInfo, check Context_Agent.DocCache:
   - file content hash unchanged -> reuse the cached Markdown directly, skip the graph
   - changed / not cached -> enter the LangGraph graph in step 4
        │
        v
4. The compiled graph in orchestrator/graph.py (thread_id = repo path + branch + function id,
   checkpointed by SqliteSaver, supports resume-from-checkpoint):

   generate (Code_Agent)
      -> validation passes -> review (Reviewer_Agent)
      -> validation fails  -> debug (Debug_Agent, retries up to 2 times, with
                     targeted fixes for the specific missing fields; if still
                     failing, marks it failed and skips this function)

   review (Reviewer_Agent)
      -> approved, or round 3 reached -> finalize (rendered to Markdown)
      -> not approved and round cap not reached -> back to generate with improvement suggestions

        │
        v
5. The finalize node renders doc_draft to Markdown and writes it back to DocCache;
   orchestrator/run.py aggregates the results for all functions and returns them to the caller
   (the CLI prints them directly; server.py stores them in job status for the VS Code extension to poll and display)
```

## Responsibility boundaries of each agent

| Agent | Input | Output | Calls the LLM? |
|---|---|---|---|
| Context_Agent | Repo path, optional git ref | List of `FunctionInfo` to process | No, purely deterministic logic |
| Code_Agent | `FunctionInfo` + optional review suggestions | `DocOutput` draft (or validation-failure info) | Yes |
| Debug_Agent | Raw output that failed validation + the specific error | Corrected `DocOutput` (or another failure record) | Yes |
| Reviewer_Agent | `FunctionInfo` + `DocOutput` draft | `ReviewResult` (approved or not + suggestions) | Yes |

## Running locally

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...

# Full scan and generate documentation
python main.py generate /path/to/some/repo

# Only process functions changed since a given commit
python main.py generate /path/to/some/repo --base-ref HEAD~1

# View the graph structure / export Mermaid
python main.py visualize --out graph.mmd

# Verify resume-from-checkpoint (per project_spec.md Step 5's requirement)
python main.py resume-demo
```

## Deploying to Railway

`Procfile` and `railway.json` only start `server.py` (FastAPI); the VS Code
extension just calls this deployed address over HTTP — no extra
infrastructure needed.
