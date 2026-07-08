"""
Basic filesystem operations shared across agents.

Design decision: why pull this out separately instead of each agent writing its own?
- Code_Agent (reads files to parse) and Context_Agent (lists changed files)
  both need the capability to "safely read a file within a repo"; pulling
  it into a tools layer ensures the path-handling logic is written once,
  avoiding inconsistent relative-path/encoding handling across agents.
"""
from __future__ import annotations

from pathlib import Path


def read_file_text(repo_root: str | Path, relative_path: str) -> str:
    """Read the full text content of a file within the repo."""
    path = Path(repo_root) / relative_path
    return path.read_text(encoding="utf-8")


def list_python_files(repo_root: str | Path) -> list[str]:
    """List the relative paths of all .py files in the repo (skipping common virtualenv/cache directories)."""
    root = Path(repo_root)
    skip_dirs = {".git", ".venv", "venv", "__pycache__", "node_modules", ".doc_agent"}
    result = []
    for path in root.rglob("*.py"):
        if any(part in skip_dirs for part in path.parts):
            continue
        result.append(str(path.relative_to(root)))
    return sorted(result)
