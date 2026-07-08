"""
CLI entry point: `python main.py <command>`.

Design decision: why argparse instead of click/typer?
- Only a handful of subcommands are needed; the standard library's argparse
  is entirely sufficient. No need to pull in an extra dependency just to
  look nicer (in line with project_spec.md's tech-selection principles).
"""
from __future__ import annotations

import argparse
import sys

from orchestrator.run import run_batch
from workflow_State.visualize import describe_graph, export_mermaid


def cmd_generate(args: argparse.Namespace) -> None:
    results = run_batch(args.repo, base_ref=args.base_ref, target_ref=args.target_ref)
    for result in results:
        if result.failed:
            print(f"[FAILED] {result.qualified_id}: {result.failure_reason}", file=sys.stderr)
            continue
        tag = "cached" if result.reused_from_cache else "generated"
        print(f"--- {result.qualified_id} ({tag}) ---")
        print(result.markdown)


def cmd_visualize(args: argparse.Namespace) -> None:
    from orchestrator.graph import build_graph

    graph = build_graph()
    print(describe_graph(graph))
    if args.out:
        export_mermaid(graph, args.out)
        print(f"\nMermaid graph written to {args.out}")


def cmd_resume_demo(_args: argparse.Namespace) -> None:
    from orchestrator.resume_demo import main as run_resume_demo

    run_resume_demo()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multi-agent code documentation generation system")
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen = subparsers.add_parser("generate", help="Generate/incrementally update documentation for a repo")
    gen.add_argument("repo", help="Path to the repository root")
    gen.add_argument("--base-ref", default=None, help="Base commit/branch to diff against; full scan if omitted")
    gen.add_argument(
        "--target-ref", default=None, help="Target commit/branch to diff against; compares the current working directory (including uncommitted changes) if omitted"
    )
    gen.set_defaults(func=cmd_generate)

    viz = subparsers.add_parser("visualize", help="Print/export the state graph structure")
    viz.add_argument("--out", default=None, help="Output path for the Mermaid text")
    viz.set_defaults(func=cmd_visualize)

    resume = subparsers.add_parser("resume-demo", help="Run the Step 5 resume-from-checkpoint verification script")
    resume.set_defaults(func=cmd_resume_demo)

    return parser


if __name__ == "__main__":
    parser = build_parser()
    parsed_args = parser.parse_args()
    parsed_args.func(parsed_args)
