"""
State graph visualization: exports the LangGraph graph structure as Mermaid text.

Design decision: why only export Mermaid text instead of drawing with a graphics library?
- LangGraph's CompiledGraph already has `get_graph().draw_mermaid()` built
  in; Mermaid text can be pasted directly into GitHub/Notion for rendering
  without an extra drawing dependency, and it's easy to copy-paste for a
  walkthrough or interview.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


def export_mermaid(compiled_graph: Any, out_path: str | Path | None = None) -> str:
    """Export the compiled LangGraph graph as Mermaid text, optionally writing it to a file."""
    mermaid_text = compiled_graph.get_graph().draw_mermaid()
    if out_path is not None:
        Path(out_path).write_text(mermaid_text, encoding="utf-8")
    return mermaid_text


def describe_graph(compiled_graph: Any) -> str:
    """Print a plain-text summary of nodes and edges, for a quick CLI sanity check of the graph structure."""
    graph = compiled_graph.get_graph()
    lines = ["Nodes:"]
    lines += [f"  - {node_id}" for node_id in graph.nodes]
    lines.append("Edges:")
    lines += [f"  - {edge.source} -> {edge.target}" for edge in graph.edges]
    return "\n".join(lines)
