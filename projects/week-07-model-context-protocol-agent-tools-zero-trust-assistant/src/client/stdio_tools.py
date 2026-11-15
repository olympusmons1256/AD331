"""Convenience operations for the local MCP stdio server."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .mcp_client import tool_result_text, tools_to_openai


def _server_params() -> StdioServerParameters:
    project_dir = Path(__file__).resolve().parents[2]
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.server.mcp_server"],
        cwd=str(project_dir),
        env=dict(os.environ),
    )


async def discover_tools() -> list[dict[str, Any]]:
    """Start the server, discover its tools, and return OpenAI-compatible schemas."""
    async with stdio_client(_server_params()) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            discovered = await session.list_tools()
            return tools_to_openai(discovered.tools)


async def call_mcp_tool(name: str, arguments: dict[str, Any]) -> str:
    """Call one tool on the local server and format its result for display."""
    async with stdio_client(_server_params()) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments)
            return tool_result_text(result)
