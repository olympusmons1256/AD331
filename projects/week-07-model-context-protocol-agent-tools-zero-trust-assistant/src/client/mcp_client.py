"""MCP stdio connection and tool-schema conversion."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def tools_to_openai(tools: Sequence[Any]) -> list[dict[str, Any]]:
    """Translate discovered MCP tools to OpenAI chat-completions function tools."""
    translated: list[dict[str, Any]] = []
    for tool in tools:
        name = tool.name
        schema = tool.inputSchema
        if not isinstance(name, str) or not isinstance(schema, Mapping):
            raise ValueError("MCP returned a tool with an invalid name or input schema.")
        translated.append({
            "type": "function",
            "function": {
                "name": name,
                "description": tool.description or "",
                "parameters": dict(schema),
            },
        })
    return translated


def tool_result_text(result: Any) -> str:
    """Convert MCP text content into the text payload expected by a tool call."""
    content = getattr(result, "content", None)
    if not isinstance(content, list):
        return str(result)
    blocks = [item.text for item in content if getattr(item, "type", None) == "text"]
    text = "\n".join(blocks)
    if getattr(result, "isError", False):
        return f"Tool error: {text or 'MCP tool returned an error.'}"
    return text or "Tool returned no text content."
