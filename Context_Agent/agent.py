"""
Context_Agent: decides "which functions actually need documentation generated this run"
(project_spec.md Step 4: incremental handling via git diff).

Scope: does not call the LLM — this is purely deterministic logic (see the
notes in prompts/context_agent_prompts.py). Its output is a list of
FunctionInfo, handed to the orchestrator to run the
Code_Agent -> Debug_Agent -> Reviewer_Agent subgraph on, one at a time.
"""
from __future__ import annotations

import json
from pathlib import Path

from guardrails_config import MAX_FUNCTIONS_PER_RUN
from workflow_State.schemas import FunctionInfo
from workflow_tools import filesystem, git_tools, tree_sitter_tool

DEFAULT_CACHE_PATH = Path(".doc_agent") / "doc_cache.json"


def find_functions_to_document(
    repo_root: str,
    base_ref: str | None,
    target_ref: str | None = None,
) -> list[FunctionInfo]:
    """Core entry point: full scan when base_ref is None, otherwise only functions covered by the diff.

    "Covered" is judged with the simplest possible line-range intersection
    check (the spec explicitly says no semantic analysis is needed): a
    function is considered changed if its [start_line, end_line] overlaps
    any diff hunk at all. target_ref=None means comparing against the
    "current working directory" (including uncommitted changes) — see the
    notes in workflow_tools.git_tools.changed_files.
    """
    if base_ref is None:
        functions = _all_functions(repo_root)
    else:
        functions = _changed_functions(repo_root, base_ref, target_ref)

    if len(functions) > MAX_FUNCTIONS_PER_RUN:
        raise RuntimeError(
            f"This run touches {len(functions)} functions, over the cap of {MAX_FUNCTIONS_PER_RUN}. "
            "This usually means base_ref is wrong (e.g. pointing at a commit from long ago) — "
            "please confirm before proceeding; if you really do need to process this many, "
            "raise guardrails_config.MAX_FUNCTIONS_PER_RUN."
        )
    return functions


def _all_functions(repo_root: str) -> list[FunctionInfo]:
    functions: list[FunctionInfo] = []
    for relative_path in filesystem.list_python_files(repo_root):
        functions.extend(tree_sitter_tool.parse_file(repo_root, relative_path))
    return functions


def _changed_functions(repo_root: str, base_ref: str, target_ref: str | None) -> list[FunctionInfo]:
    functions: list[FunctionInfo] = []
    for relative_path in git_tools.changed_files(repo_root, base_ref, target_ref):
        if not relative_path.endswith(".py") or not (Path(repo_root) / relative_path).exists():
            continue  # Skip non-Python files, and files deleted in this diff

        changed_ranges = git_tools.changed_line_ranges(repo_root, relative_path, base_ref, target_ref)
        if not changed_ranges:
            continue

        for func in tree_sitter_tool.parse_file(repo_root, relative_path):
            if _overlaps_any(func.start_line, func.end_line, changed_ranges):
                functions.append(func)
    return functions


def _overlaps_any(start: int, end: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= r_end and end >= r_start for r_start, r_end in ranges)


class DocCache:
    """The simplest possible "has the file content hash changed" cache (per spec, no semantic hashing).

    Key is FunctionInfo.qualified_id, value stores (content_hash,
    markdown). A cache hit means the function's existing doc is reused
    directly, without going through the graph and calling the LLM again.
    """

    def __init__(self, path: str | Path = DEFAULT_CACHE_PATH):
        self.path = Path(path)
        self._data: dict[str, dict[str, str]] = {}
        if self.path.exists():
            self._data = json.loads(self.path.read_text(encoding="utf-8"))

    def get(self, qualified_id: str, content_hash: str) -> str | None:
        entry = self._data.get(qualified_id)
        if entry and entry.get("content_hash") == content_hash:
            return entry.get("markdown")
        return None

    def set(self, qualified_id: str, content_hash: str, markdown: str) -> None:
        self._data[qualified_id] = {"content_hash": content_hash, "markdown": markdown}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
