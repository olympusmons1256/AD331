from types import SimpleNamespace
import asyncio

import pytest

from src.client.mcp_client import tool_result_text, tools_to_openai
from src.client.stdio_tools import discover_tools
from src.client.agent_loop import run_agent


def test_mcp_schema_maps_to_openai_function_shape() -> None:
    tool = SimpleNamespace(
        name="query_sql_database",
        description="Read-only query",
        inputSchema={"type": "object", "properties": {"sql_query": {"type": "string"}}},
    )
    assert tools_to_openai([tool]) == [{
        "type": "function",
        "function": {
            "name": "query_sql_database",
            "description": "Read-only query",
            "parameters": {"type": "object", "properties": {"sql_query": {"type": "string"}}},
        },
    }]


def test_invalid_mcp_schema_is_not_silently_accepted() -> None:
    with pytest.raises(ValueError):
        tools_to_openai([SimpleNamespace(name=None, inputSchema={})])


def test_error_tool_result_remains_visible_to_model() -> None:
    result = SimpleNamespace(content=[SimpleNamespace(type="text", text="rejected")], isError=True)
    assert tool_result_text(result) == "Tool error: rejected"


def test_stdio_server_discovers_all_tools() -> None:
    definitions = asyncio.run(discover_tools())
    names = {item["function"]["name"] for item in definitions}
    assert names == {
        "query_sql_database",
        "get_live_weather",
        "evaluate_math_expression",
    }


def test_agent_executes_mcp_tool_and_sends_correlated_result() -> None:
    class AssistantToolMessage:
        content = None
        tool_calls = [SimpleNamespace(
            id="call-1",
            function=SimpleNamespace(name="evaluate_math_expression", arguments='{"expression":"2 + 3"}'),
        )]

        def model_dump(self, exclude_none=True):
            return {
                "role": "assistant",
                "tool_calls": [{
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "evaluate_math_expression",
                        "arguments": '{"expression":"2 + 3"}',
                    },
                }],
            }

    class FakeCompletions:
        def __init__(self):
            self.calls = 0

        async def create(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                assert {item["function"]["name"] for item in kwargs["tools"]} == {
                    "query_sql_database", "get_live_weather", "evaluate_math_expression"
                }
                return SimpleNamespace(choices=[SimpleNamespace(message=AssistantToolMessage())])
            tool_result = next(item for item in kwargs["messages"] if item["role"] == "tool")
            assert tool_result["tool_call_id"] == "call-1"
            assert tool_result["content"] == "5.0"
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="The result is 5.", tool_calls=None))]
            )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    answer, trace = asyncio.run(run_agent("Calculate 2 + 3", client=fake_client))
    assert answer == "The result is 5."
    assert trace[0]["tool"] == "evaluate_math_expression"
    assert trace[0]["result"] == "5.0"
