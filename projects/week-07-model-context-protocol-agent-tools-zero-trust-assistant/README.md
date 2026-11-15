# Week 07: Zero-trust MCP operations assistant

An interactive operations assistant built around the Model Context Protocol (MCP). A local FastMCP server exposes three tools: a bounded, read-only SQLite query runner; current weather from Open-Meteo; and a deterministic arithmetic evaluator. The Streamlit host discovers the server's tools over stdio and can pass those schemas to an OpenAI tool-calling loop.

The bundled operations data is synthetic and for coursework demonstration only. This is not a production service or a security certification.

## Architecture

- `src/server/mcp_server.py` exposes `query_sql_database`, `get_live_weather`, and `evaluate_math_expression`.
- `src/server/tools/sql_tool.py` opens the database with SQLite `mode=ro`, enforces authorizer allowlists for schema reads and built-in functions, rejects non-SELECT/WITH query starts, and bounds query time, length, row count, and response size. The SQLite authorizer is the security boundary, not the initial keyword check.
- `src/server/tools/math_tool.py` interprets a small Python expression AST. It never uses `eval` or `exec`; allowed operations, functions, AST size, exponent, and result magnitude are constrained.
- `src/server/tools/weather_tool.py` calls Open-Meteo geocoding and forecast APIs with request timeouts and returns only selected current fields.
- `src/client/agent_loop.py` discovers MCP tools dynamically, maps MCP JSON schemas to OpenAI chat-completions function definitions, executes calls by discovered name, appends correlated `role="tool"` results, and stops after a bounded number of model turns.
- `src/app.py` provides the operator chat, live schema inspector, and direct security workbench. The server communicates with the host over stdio; it does not listen on a network port.

The example seed contains 10 customers, 10 products, 10 orders, and 10 inventory records. Recreate it from this directory with `python -m src.data_seed`.

## Local setup

Requires Python 3.11–3.13. From this directory:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp .env.example .env
streamlit run src/app.py
```

The direct workbench can exercise the local database and math tool without an OpenAI key. The natural-language operator chat requires `OPENAI_API_KEY` and uses `OPENAI_MODEL` (default `gpt-4o-mini`). Weather requests need outbound network access but no API key. The application loads `.env` without overriding existing environment variables.

The included database is tracked in `data/enterprise_ops.db`; its default path is resolved from the project directory. `DATABASE_PATH` may point to a different SQLite file for local testing, but the query tool still permits reads only from the four sample table names. Only use data you are authorized to access. OpenAI receives the user prompt and tool results; weather requests disclose the requested city to Open-Meteo. Avoid entering sensitive information.

## Docker

Option A runs Streamlit and its local MCP child process in one container:

```sh
cp .env.example .env
# Add OPENAI_API_KEY to .env only if using operator chat.
docker compose up --build
```

Open http://localhost:8501. Compose binds the UI to loopback, runs the container with a read-only root filesystem and no-new-privileges, and exposes no MCP network listener. The database is bundled into the image and used read-only. Stop with `docker compose down`.

## Tests and limitations

Run the offline suite with `pytest -q`. It covers query reads and denial cases, math safety, schema translation, result error propagation, and invalid input handling. The weather tests avoid live network calls. Live weather and OpenAI integration checks depend on external services, credentials where applicable, and network availability; they are not part of the deterministic suite.

SQLite read-only mode prevents database writes; an authorizer additionally denies non-read operations and tables outside the sample schema. Query timeout, row, and input-size limits reduce resource use but do not constitute OS-level process isolation. Weather content is external and untrusted. The system prompt is not a security boundary; tool enforcement remains server-side. The OpenAI tool loop validates tool names and argument JSON shape, has a fixed turn limit, and reports MCP error results rather than representing them as success. This demonstration has no authentication, tenant isolation, operational SLA, or independent penetration-test results.
