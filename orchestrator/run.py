"""
Batch run entry point: chains Context_Agent (decides which functions to
process) together with orchestrator/graph.py (the single-function
generate-review graph), and wires in resume-from-checkpoint.

Design decision: why is thread_id two-tiered — "batch thread_id + function qualified_id"?
- The batch level (repo path + branch) identifies "which run this is";
  splitting further at the function level accounts for interruption
  possibly happening "midway through the Generator-Reflector loop on
  function #5" — only by checkpointing each function's graph state
  independently can a restart resume precisely from that function's
  interruption point, instead of re-running functions that already
  finished.
"""
from __future__ import annotations

from dataclasses import dataclass

from Context_Agent.agent import DocCache, find_functions_to_document
from orchestrator.graph import build_graph
from workflow_State.memory import build_thread_id, get_checkpointer
from workflow_State.state import DocGenState
from workflow_tools import git_tools


@dataclass
class RunResult:
    qualified_id: str
    markdown: str | None
    reused_from_cache: bool
    failed: bool
    failure_reason: str = ""


def run_batch(repo_root: str, base_ref: str | None, target_ref: str | None = None) -> list[RunResult]:
    """Run one full batch over a repo: find the functions that need processing -> run the graph on each -> aggregate results."""
    branch = git_tools.current_branch(repo_root)
    batch_thread_id = build_thread_id(repo_root, branch)

    functions = find_functions_to_document(repo_root, base_ref, target_ref)
    cache = DocCache()

    results: list[RunResult] = []
    with get_checkpointer() as checkpointer:
        compiled_graph = build_graph(checkpointer=checkpointer)

        for func in functions:
            content_hash = git_tools.file_content_hash(repo_root, func.file_path)
            cached_markdown = cache.get(func.qualified_id, content_hash)
            if cached_markdown is not None:
                results.append(RunResult(func.qualified_id, cached_markdown, reused_from_cache=True, failed=False))
                continue

            final_state = _run_or_resume(compiled_graph, func, f"{batch_thread_id}::{func.qualified_id}")

            if final_state.final_markdown:
                cache.set(func.qualified_id, content_hash, final_state.final_markdown)
            results.append(
                RunResult(
                    func.qualified_id,
                    final_state.final_markdown,
                    reused_from_cache=False,
                    failed=final_state.failed,
                    failure_reason=final_state.failure_reason,
                )
            )

        cache.save()
    return results


def _run_or_resume(compiled_graph, function_info, thread_id: str) -> DocGenState:
    """The key to resume-from-checkpoint: first check whether this thread_id has a half-finished checkpoint.

    - Never run before: pass the initial state, start from the generate node.
    - Ran halfway (process killed/crashed): pass None, and LangGraph
      resumes from the last checkpointed node, without re-executing nodes
      that already completed.
    - Already finished: just read the final state from the checkpoint,
      without calling the LLM again.
    """
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = compiled_graph.get_state(config)

    if snapshot.values and not snapshot.next:
        return DocGenState.model_validate(snapshot.values)

    graph_input = None if snapshot.values else DocGenState(function_info=function_info)
    result = compiled_graph.invoke(graph_input, config=config)
    return DocGenState.model_validate(result)
