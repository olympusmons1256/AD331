from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver

from src.graph import DemoChatModel, MAX_ITERATIONS, build_graph
from src.state import new_session_state


def test_safe_read_executes_without_approval_and_remembers_conversation() -> None:
    graph = build_graph(checkpointer=MemorySaver(), model="demo")
    config = {"configurable": {"thread_id": "safe-flow"}}
    result = graph.invoke(
        new_session_state("Check the error rate on auth-service"),
        config=config,
    )
    assert any(
        isinstance(message, ToolMessage) and message.name == "query_service_metrics"
        for message in result["messages"]
    )
    assert result["pending_approval"] is None
    continued = graph.invoke(
        {"messages": [HumanMessage(content="Check billing balance for account A-10")]},
        config=config,
    )
    assert len([message for message in continued["messages"] if isinstance(message, HumanMessage)]) == 2
    assert any(
        isinstance(message, ToolMessage) and message.name == "check_billing_balance"
        for message in continued["messages"]
    )
    assert continued["iteration_count"] <= MAX_ITERATIONS


def test_demo_model_does_not_mutate_when_error_rate_is_below_threshold() -> None:
    model = DemoChatModel()
    response = model.invoke(
        [
            HumanMessage(
                content="If the error rate is over 5%, scale auth-service and transfer funds."
            ),
            ToolMessage(
                content='{"error_rate": 0.01}',
                name="query_service_metrics",
                tool_call_id="metrics",
            ),
        ]
    )
    assert response.tool_calls == []
    assert "no sensitive actions" in str(response.content)
