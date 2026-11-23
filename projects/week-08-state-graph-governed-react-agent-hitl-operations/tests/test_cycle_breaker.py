from src.circuit_breaker import is_consecutive_duplicate, tool_call_fingerprint
from src.graph import DemoChatModel, build_graph
from src.state import new_session_state
from langgraph.checkpoint.memory import MemorySaver


def test_fingerprint_ignores_argument_insertion_order() -> None:
    first = tool_call_fingerprint("example", {"a": 1, "b": 2})
    reordered = tool_call_fingerprint("example", {"b": 2, "a": 1})
    assert first == reordered


def test_duplicate_detector_only_compares_consecutive_calls() -> None:
    fingerprint = tool_call_fingerprint("example", {"a": 1})
    other = tool_call_fingerprint("example", {"a": 2})
    assert is_consecutive_duplicate(fingerprint, [other, fingerprint])
    assert not is_consecutive_duplicate(fingerprint, [fingerprint, other])


def test_repeated_failing_call_terminates_without_unbounded_reasoning() -> None:
    graph = build_graph(checkpointer=MemorySaver(), model=DemoChatModel())
    config = {"configurable": {"thread_id": "repeat-failure"}}
    result = graph.invoke(
        new_session_state("Show the loop protection demo", repeat_failure_demo=True),
        config=config,
    )
    state = graph.get_state(config).values
    assert state["iteration_count"] == 2
    assert "Repeated tool invocation blocked" in result["messages"][-1].content
    assert len(state["executed_tool_hashes"]) == 1
