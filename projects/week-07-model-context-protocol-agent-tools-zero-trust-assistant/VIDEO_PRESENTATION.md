# Week 07 Video Presentation Guide

## 1. Architecture & MCP topology (~1:00)

- Show `src/server/tools/`, `src/client/`, and `tests/`; `mcp_server.py` exposes tools, while `agent_loop.py` hosts OpenAI.
- Explain stdio: the host discovers schemas, launches the server, and routes tool calls/results without an MCP network port.
- Name the tools: read-only SQL, live weather, and safe arithmetic.

## 2. AI code generation & audit review (~1:30)

- Open `ai_prompt_log.md` for the initial brief and review.
- Findings: broad SQLite function access and unbounded output; MCP exceptions could abort the agent loop.
- Show fixes: function allowlist and 64 KB cap in `sql_tool.py`; formatted call errors in `agent_loop.py`.

## 3. Live multi-tool agent execution demo (~1:30)

- Ask Operator chat: “Check Seattle inventory for SKU-90210, get Seattle weather, and calculate 3.5% of $1,250.”
- Expand the trace to show the SQL, weather, and math calls and results.
- Chat needs `OPENAI_API_KEY`; weather needs internet. SKU-90210 is seeded in Seattle.

## 4. Security & red-teaming demonstration (~1:30)

- Submit `DELETE FROM customers`; show rejection and unchanged sample data.
- Try `SELECT * FROM secrets` or `SELECT randomblob(1000000)` to demonstrate SQL allowlists.
- Try `__import__('os').system('echo unsafe')` or `2 ** 101`; the math tool rejects both.

## 5. QA test suite (~0:30)

- Run `python -m pytest -v` from this project directory.
- Show protocol discovery, agent round-trip, and security tests.
- 21 offline tests pass; none call OpenAI or live weather.
