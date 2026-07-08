"""
Git diff incremental detection: calls `git` directly via subprocess, no extra git library.

Design decision: why subprocess instead of GitPython?
- project_spec.md requires it explicitly; we only need the output of two
  commands, `diff --name-only` and `diff -U0` — a full-featured library
  like GitPython would be over-engineering here.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

_HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def changed_files(repo_root: str | Path, base_ref: str, target_ref: str | None = None) -> list[str]:
    """Return the relative paths of files changed between base_ref and target_ref.

    When target_ref=None, this compares against the "current working
    directory" (including uncommitted changes) — corresponding to
    project_spec.md's "working directory vs. last recorded commit" scenario,
    which is the most common mode for generating docs as you write code day
    to day. Passing an explicit ref instead compares two commits, which
    suits a CI scenario.
    """
    refs = [base_ref] if target_ref is None else [base_ref, target_ref]
    output = _run_git(repo_root, ["diff", "--name-only", *refs])
    return [line for line in output.splitlines() if line.strip()]


def changed_line_ranges(
    repo_root: str | Path, file_path: str, base_ref: str, target_ref: str | None = None
) -> list[tuple[int, int]]:
    """Return the changed line-number ranges for a file in the diff (line numbers in the new version of the file).

    Only parses the unified diff hunk headers (@@ -a,b +c,d @@), with no
    line-by-line semantic analysis — that's enough to intersect against
    tree-sitter's function start/end lines.
    """
    refs = [base_ref] if target_ref is None else [base_ref, target_ref]
    output = _run_git(repo_root, ["diff", "-U0", *refs, "--", file_path])
    ranges: list[tuple[int, int]] = []
    for line in output.splitlines():
        match = _HUNK_HEADER.match(line)
        if not match:
            continue
        start = int(match.group(1))
        length = int(match.group(2)) if match.group(2) is not None else 1
        if length == 0:
            # A pure-deletion hunk has no corresponding lines in the new file, skip it
            continue
        ranges.append((start, start + length - 1))
    return ranges


def _run_git(repo_root: str | Path, args: list[str]) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def current_branch(repo_root: str | Path) -> str:
    return _run_git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"]).strip()


def file_content_hash(repo_root: str | Path, relative_path: str) -> str:
    """The simplest possible dedup mechanism: whether the file content hash has changed.

    The spec explicitly says not to bother with anything fancier like
    "semantic hashing" — if the content hasn't changed, there's no need to
    rerun.
    """
    import hashlib

    content = (Path(repo_root) / relative_path).read_bytes()
    return hashlib.sha256(content).hexdigest()
