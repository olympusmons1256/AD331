"""Streamlit operator console for the MCP tools and agent."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from src.client.agent_loop import run_agent
from src.client.stdio_tools import call_mcp_tool, discover_tools
from src.data_seed import seed_database

PROJECT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_DIR / ".env", override=False)


def _run(coro):
    return asyncio.run(coro)


st.set_page_config(page_title="MCP Operations Assistant", page_icon="🧰", layout="wide")
st.title("MCP Operations Assistant")
st.caption("A local MCP stdio server with read-only data, deterministic math, and live weather tools.")

with st.sidebar:
    st.subheader("Configuration")
    st.write(f"Model: `{os.getenv('OPENAI_MODEL', 'gpt-4o-mini')}`")
    st.write("OpenAI agent: " + ("ready" if os.getenv("OPENAI_API_KEY") else "API key required"))
    if st.button("Reset bundled sample database"):
        seed_database(PROJECT_DIR / "data" / "enterprise_ops.db")
        st.success("Bundled sample database reset.")
    if st.button("Discover MCP tools"):
        try:
            st.session_state["tool_definitions"] = _run(discover_tools())
            st.success(f"Discovered {len(st.session_state['tool_definitions'])} tools.")
        except Exception as exc:
            st.error(f"MCP discovery failed: {exc}")

chat_tab, inspector_tab, workbench_tab = st.tabs(["Operator chat", "MCP inspector", "Security workbench"])

with chat_tab:
    if "messages" not in st.session_state:
        st.session_state["messages"] = []
    for item in st.session_state["messages"]:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
            if item.get("trace"):
                with st.expander("Tool execution trace"):
                    st.json(item["trace"])
    prompt = st.chat_input("Ask a question requiring database, weather, or arithmetic tools")
    if prompt:
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                answer, trace = _run(run_agent(prompt))
                st.markdown(answer)
                if trace:
                    with st.expander("Tool execution trace", expanded=True):
                        st.json(trace)
                st.session_state["messages"].append(
                    {"role": "assistant", "content": answer, "trace": trace}
                )
            except Exception as exc:
                st.error(f"Agent request failed: {exc}")
                st.session_state["messages"].append(
                    {"role": "assistant", "content": f"Request failed: {exc}"}
                )

with inspector_tab:
    st.subheader("Live protocol discovery")
    if st.button("List tools from MCP server", key="inspector_discover"):
        try:
            st.session_state["tool_definitions"] = _run(discover_tools())
        except Exception as exc:
            st.error(f"Tool discovery failed: {exc}")
    definitions = st.session_state.get("tool_definitions", [])
    if definitions:
        st.json(definitions)
    else:
        st.info("Discover tools to view the server-provided names, descriptions, and JSON schemas.")
    st.caption("The UI launches the server as a child process over stdio; no MCP port is exposed.")

with workbench_tab:
    st.subheader("Direct tool checks")
    st.warning("Database queries are read-only and limited to the bundled sample tables. Weather checks require network access.")
    selection = st.selectbox(
        "MCP tool",
        ["query_sql_database", "evaluate_math_expression", "get_live_weather"],
    )
    if selection == "query_sql_database":
        argument = st.text_area(
            "SQL query",
            "SELECT sku, warehouse_city, quantity FROM inventory LIMIT 10",
        )
        arguments = {"sql_query": argument}
    elif selection == "evaluate_math_expression":
        argument = st.text_input("Expression", "1250 * 0.035")
        arguments = {"expression": argument}
    else:
        argument = st.text_input("City", "Seattle")
        arguments = {"city": argument}
    if st.button("Call selected MCP tool", key="workbench_call"):
        try:
            result = _run(call_mcp_tool(selection, arguments))
            try:
                st.json(json.loads(result))
            except json.JSONDecodeError:
                st.code(result)
        except Exception as exc:
            st.error(f"Tool call failed: {exc}")
