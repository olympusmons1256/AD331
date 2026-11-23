from __future__ import annotations

from typing import Annotated, Literal, NotRequired, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage
from langgraph.graph.message import add_messages


class ToolCall(TypedDict):
    id: str
    name: str
    args: dict[str, object]


class ApprovalTicket(TypedDict):
    id: str
    name: str
    args: dict[str, object]
    is_sensitive: bool


class AuditEntry(TypedDict):
    node: str
    detail: str


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    iteration_count: int
    executed_tool_hashes: list[str]
    tool_call_index: int
    current_tool_calls: list[ToolCall]
    active_tool_call: ToolCall | None
    pending_approval: ApprovalTicket | None
    approval_status: Literal["APPROVED", "REJECTED"] | None
    error_message: str | None
    audit_log: list[AuditEntry]


def new_session_state(user_message: str, *, repeat_failure_demo: bool = False) -> AgentState:
    """Create the initial state for a new conversation thread."""
    messages: list[AnyMessage] = []
    if repeat_failure_demo:
        from langchain_core.messages import SystemMessage

        messages.append(
            SystemMessage(
                content=(
                    "REPEAT_FAILURE_DEMO: call simulate_retriable_failure with "
                    '{"operation": "demo"} and retry that exact call once after its error.'
                )
            )
        )
    messages.append(HumanMessage(content=user_message))
    return {
        "messages": messages,
        "iteration_count": 0,
        "executed_tool_hashes": [],
        "tool_call_index": 0,
        "current_tool_calls": [],
        "active_tool_call": None,
        "pending_approval": None,
        "approval_status": None,
        "error_message": None,
        "audit_log": [],
    }
