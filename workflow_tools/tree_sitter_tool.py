"""
Parse function-level structured info using Tree-sitter (the tree-sitter-python bindings).

Design decision: why not just hand the LLM the whole file's source?
- The core ask in project_spec.md Step 2: 90% of the characters in a file
  (imports, unrelated functions, comments) do nothing to help "write docs
  for this one function". Using tree-sitter to extract the function
  name/parameters/return-type annotation/which functions it calls, then
  converting that to FunctionInfo, usually cuts the token count fed to the
  LLM down to a small fraction of the original file — and what's left is
  all strongly relevant.
"""
from __future__ import annotations

from pathlib import Path

import tree_sitter_python as tspython
from tree_sitter import Language, Node, Parser

from workflow_State.schemas import FunctionInfo

_PY_LANGUAGE = Language(tspython.language())


def _get_parser() -> Parser:
    return Parser(_PY_LANGUAGE)


def parse_functions(file_path: str, source: str) -> list[FunctionInfo]:
    """Parse a chunk of Python source and return structured info for every function/method in it.

    Includes both top-level functions and class methods, without
    distinguishing between them — for the "generate documentation" task,
    whether the caller is a method doesn't affect the doc structure, so
    there's no need to model that distinction separately.
    """
    parser = _get_parser()
    source_bytes = source.encode("utf-8")
    tree = parser.parse(source_bytes)

    results: list[FunctionInfo] = []
    _walk(tree.root_node, source_bytes, file_path, results)
    return results


def _walk(node: Node, source_bytes: bytes, file_path: str, results: list[FunctionInfo]) -> None:
    if node.type == "function_definition":
        results.append(_extract_function_info(node, source_bytes, file_path))
    for child in node.children:
        _walk(child, source_bytes, file_path, results)


def _extract_function_info(node: Node, source_bytes: bytes, file_path: str) -> FunctionInfo:
    name_node = node.child_by_field_name("name")
    params_node = node.child_by_field_name("parameters")
    return_type_node = node.child_by_field_name("return_type")
    body_node = node.child_by_field_name("body")

    name = _text(name_node, source_bytes) if name_node else "<anonymous>"
    parameters = _extract_parameters(params_node, source_bytes) if params_node else []
    return_type = _text(return_type_node, source_bytes) if return_type_node else None
    docstring = _extract_docstring(body_node, source_bytes) if body_node else None
    calls = _extract_calls(body_node, source_bytes) if body_node else []

    return FunctionInfo(
        name=name,
        file_path=file_path,
        start_line=node.start_point[0] + 1,
        end_line=node.end_point[0] + 1,
        parameters=parameters,
        return_type=return_type,
        calls=sorted(set(calls)),
        docstring=docstring,
        source=_text(node, source_bytes),
    )


def _extract_parameters(params_node: Node, source_bytes: bytes) -> list[str]:
    params = []
    for child in params_node.children:
        if child.type in ("identifier", "typed_parameter", "typed_default_parameter", "default_parameter"):
            params.append(_text(child, source_bytes))
    return params


def _extract_docstring(body_node: Node, source_bytes: bytes) -> str | None:
    first_stmt = body_node.children[0] if body_node.children else None
    if first_stmt and first_stmt.type == "expression_statement":
        expr = first_stmt.children[0] if first_stmt.children else None
        if expr and expr.type == "string":
            return _text(expr, source_bytes).strip("\"' \n")
    return None


def _extract_calls(body_node: Node, source_bytes: bytes) -> list[str]:
    """Collect the called name from every `call` node in the function body (no alias resolution — good enough for this)."""
    calls: list[str] = []
    stack = [body_node]
    while stack:
        current = stack.pop()
        if current.type == "call":
            func_node = current.child_by_field_name("function")
            if func_node is not None:
                calls.append(_text(func_node, source_bytes))
        stack.extend(current.children)
    return calls


def _text(node: Node, source_bytes: bytes) -> str:
    return source_bytes[node.start_byte:node.end_byte].decode("utf-8")


def parse_file(repo_root: str | Path, relative_path: str) -> list[FunctionInfo]:
    """Convenience helper: read a file straight from the repo path and parse it."""
    full_path = Path(repo_root) / relative_path
    source = full_path.read_text(encoding="utf-8")
    return parse_functions(relative_path, source)
