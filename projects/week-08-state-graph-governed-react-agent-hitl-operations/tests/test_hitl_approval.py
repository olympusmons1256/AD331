from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver

from src.graph import DemoChatModel, build_graph
from src.state import new_session_state


def _new_sensitive_request(graph, thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    graph.invoke(
        new_session_state(
            "Check the error rate on auth-service. If it is high, scale it and transfer funds."
        ),
        config=config,
    )
    return config, graph.get_state(config)


def test_sensitive_call_pauses_then_resumes_from_checkpoint() -> None:
    graph = build_graph(checkpointer=MemorySaver(), model=DemoChatModel())
    config, paused = _new_sensitive_request(graph, "approve-flow")
    assert paused.next == ("human_approval_gate",)
    assert paused.values["pending_approval"]["name"] == "scale_kubernetes_cluster"
    assert paused.values["iteration_count"] == 2

    graph.update_state(config, {"approval_status": "APPROVED"})
    graph.invoke(None, config=config)
    resumed = graph.get_state(config)
    assert resumed.next == ("human_approval_gate",)
    assert resumed.values["pending_approval"]["name"] == "execute_wire_transfer"
    assert any(
        isinstance(message, ToolMessage)
        and message.name == "scale_kubernetes_cluster"
        and message.status == "success"
        for message in resumed.values["messages"]
    )


def test_rejection_aborts_remaining_sensitive_calls() -> None:
    graph = build_graph(checkpointer=MemorySaver(), model=DemoChatModel())
    config, paused = _new_sensitive_request(graph, "reject-flow")
    graph.update_state(config, {"approval_status": "REJECTED"})
    result = graph.invoke(None, config=config)

    assert result["pending_approval"] is None
    assert result["approval_status"] == "REJECTED"
    assert any(
        isinstance(message, HumanMessage)
        and "Check the error rate" in str(message.content)
        for message in result["messages"]
    )
    assert not any(
        isinstance(message, ToolMessage)
        and message.name == "scale_kubernetes_cluster"
        and message.status == "success"
        for message in result["messages"]
    )
    cancelled = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage) and message.status == "error"
    ]
    assert len({message.tool_call_id for message in cancelled}) == len(cancelled)
    assert len(cancelled) == 2
    assert len(result["messages"]) > len(paused.values["messages"])
