"""
The verification script required by project_spec.md Step 5: simulates
"getting interrupted midway through," proving that re-running with the
same thread_id resumes from the interruption point instead of starting
over from scratch.

Usage:
    python -m orchestrator.resume_demo

Approach: monkeypatch call_llm so it returns normally on the first call,
then raises on the second call (i.e. the review node) to simulate a
process crash; on the first rerun with the same thread_id, verify that
the generate node is not called again.
"""
from __future__ import annotations

from unittest.mock import patch

from orchestrator.graph import build_graph
from workflow_State.schemas import FunctionInfo
from workflow_State.state import DocGenState

VALID_DOC_JSON = (
    '{"summary": "Example function", "parameters": "None", "returns": "No return value", "raises": "No known exceptions"}'
)


def main() -> None:
    call_count = {"n": 0}

    def flaky_call_llm(system_prompt: str, user_prompt: str) -> str:
        call_count["n"] += 1
        if call_count["n"] == 2:
            raise RuntimeError("Simulated process crash: the second LLM call (review node) failed")
        return VALID_DOC_JSON

    function_info = FunctionInfo(
        name="example",
        file_path="example.py",
        start_line=1,
        end_line=2,
        parameters=[],
        return_type=None,
        calls=[],
        docstring=None,
        source="def example():\n    pass\n",
    )

    from langgraph.checkpoint.memory import MemorySaver

    from workflow_State.memory import _ALLOWED_MSGPACK_MODULES
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

    checkpointer = MemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=_ALLOWED_MSGPACK_MODULES))
    graph = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "resume-demo"}}

    with patch("Code_Agent.agent.call_llm", side_effect=flaky_call_llm), patch(
        "Reviewer_Agent.agent.call_llm", side_effect=flaky_call_llm
    ):
        try:
            graph.invoke(DocGenState(function_info=function_info), config=config)
            raise AssertionError("Expected the first run to crash at the review node")
        except RuntimeError as exc:
            print(f"[First run] crashed as expected: {exc}")

    assert call_count["n"] == 2, "generate (call #1) + review (call #2) should each be called once before crashing"

    def generate_should_not_be_called(*_args, **_kwargs):
        raise AssertionError("resume should not re-execute the already-completed generate node")

    with patch("Reviewer_Agent.agent.call_llm", return_value='{"approved": true, "suggestions": ""}'):
        with patch("Code_Agent.agent.call_llm", side_effect=generate_should_not_be_called):
            result = graph.invoke(None, config=config)

    print(f"[Second run] resumed from the interruption point (generate node was not called again), final document:\n{result['final_markdown']}")
    print("Resume-from-checkpoint verification passed.")


if __name__ == "__main__":
    main()
