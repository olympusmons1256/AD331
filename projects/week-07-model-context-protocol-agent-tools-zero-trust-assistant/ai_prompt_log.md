# AI prompt and security review log

## Initial implementation brief

Create a Python 3.11+ MCP server exposing a read-only SQLite query tool, current-weather REST tool, and safe arithmetic AST tool. Add an MCP stdio client that discovers tool schemas dynamically, translates them to OpenAI function definitions, executes chained tool calls with matching tool-call IDs, and stops at a bounded number of turns. Provide a Streamlit console, synthetic operations database, focused tests, and a Docker deployment example.

## Design and verification notes

- SQLite is opened with `mode=ro`; its authorizer allows `SELECT`, reads only from the four sample tables, and permits only a small built-in function allowlist. Other SQLite actions, including DDL, DML, `ATTACH`, and `PRAGMA`, are denied. Query time, input size, row count, and serialized response size are bounded. A SQL prefix check is only an early rejection; it is not the security control.
- Arithmetic is evaluated by an explicit AST interpreter. Calls, attributes, comprehensions, subscripts, and arbitrary names are rejected. Expression size, node count, exponent, and magnitude are bounded.
- The MCP client uses discovered schemas and server-provided tool names rather than hardcoded OpenAI schemas. Tool arguments are parsed as JSON objects, tool call IDs are carried into `role="tool"` messages, and the number of model turns is capped.
- OpenAI tool output and weather responses are external/untrusted input. The system prompt asks the model to treat tool content as data, but the prompt is not relied on for access control.
- Database and math checks are offline and deterministic. The live weather API and OpenAI model are deliberately not called by tests; report them as external integration dependencies, not verified tests.

## Findings from the initial implementation pass

- The first SQL-tool pass denied `load_extension` but otherwise permitted SQLite functions and had no serialized response-size limit. The final implementation uses a small function allowlist and rejects results over 64 KB, in addition to the time, row, and input limits.
- The first agent-loop pass handled malformed JSON arguments but did not convert exceptions from `session.call_tool()` into tool results. The final loop includes an explicit MCP-call error in the matching `role="tool"` response so the model can report the failure.
- These are findings from the initial implementation pass, not claims that `eval()` or an unsafe regex-only SQL check was present in the final project.

## Security test coverage

`tests/test_security.py` checks rejection of DDL/DML, `ATTACH`, `PRAGMA`, extension loading, reads from unapproved tables, code-execution-shaped math input, attribute access, and excessive exponents. `tests/test_server_tools.py` checks a sample read, arithmetic, and empty weather input. `tests/test_mcp_client.py` checks schema shape, invalid tool metadata, and explicit error-result formatting.
