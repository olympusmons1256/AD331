"""Read-only, bounded SQLite query execution."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import quote

_LEADING_SQL_COMMENTS = re.compile(r"^(?:(?:\s+)|(?:--[^\n]*(?:\n|$))|(?:/\*.*?\*/))*", re.DOTALL)
_ALLOWED_TABLES = frozenset({"customers", "orders", "products", "inventory"})
_ALLOWED_FUNCTIONS = frozenset({
    "abs", "avg", "coalesce", "count", "date", "datetime", "ifnull", "instr",
    "length", "lower", "max", "min", "nullif", "round", "strftime", "substr",
    "sum", "time", "upper",
})
_MAX_ROWS = 100
_TIMEOUT_SECONDS = 2.0
_MAX_SQL_LENGTH = 4000
_MAX_RESULT_BYTES = 64_000


def _database_path() -> Path:
    configured = os.environ.get("DATABASE_PATH", "data/enterprise_ops.db")
    path = Path(configured)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[3] / path
    return path


def _authorize(action: int, arg1: str | None, arg2: str | None, _db: str | None, _source: str | None) -> int:
    """Permit reads from the sample schema and deny all database mutation."""
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        return sqlite3.SQLITE_OK if (arg1 or "").lower() in _ALLOWED_TABLES else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        function_name = (arg2 or arg1 or "").lower()
        return sqlite3.SQLITE_OK if function_name in _ALLOWED_FUNCTIONS else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def query_database(sql_query: str) -> str:
    """Run one read-only SELECT against the bundled operations database."""
    if not isinstance(sql_query, str) or not sql_query.strip():
        return json.dumps({"error": "A non-empty SQL query is required."})
    if len(sql_query) > _MAX_SQL_LENGTH:
        return json.dumps({"error": f"Query exceeds the {_MAX_SQL_LENGTH}-character limit."})
    statement = _LEADING_SQL_COMMENTS.sub("", sql_query).strip()
    if not re.match(r"(?is)^(SELECT|WITH)\b", statement):
        return json.dumps({"error": "Only SELECT queries are allowed."})

    path = _database_path()
    if not path.is_file():
        return json.dumps({"error": "The sample database is unavailable."})
    uri = f"file:{quote(str(path.resolve()), safe='/')}?mode=ro"
    connection: sqlite3.Connection | None = None
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=_TIMEOUT_SECONDS)
        connection.row_factory = sqlite3.Row
        connection.set_authorizer(_authorize)
        deadline = time.monotonic() + _TIMEOUT_SECONDS
        connection.set_progress_handler(
            lambda: 1 if time.monotonic() >= deadline else 0,
            1000,
        )
        cursor = connection.execute(sql_query)
        rows = cursor.fetchmany(_MAX_ROWS + 1)
        if len(rows) > _MAX_ROWS:
            return json.dumps({"error": f"Query result exceeds the {_MAX_ROWS}-row limit."})
        payload = json.dumps(
            {
                "columns": [column[0] for column in cursor.description or ()],
                "rows": [dict(row) for row in rows],
            },
            ensure_ascii=False,
        )
        if len(payload.encode("utf-8")) > _MAX_RESULT_BYTES:
            return json.dumps({"error": f"Query result exceeds the {_MAX_RESULT_BYTES}-byte response limit."})
        return payload
    except sqlite3.Error:
        return json.dumps({"error": "Query rejected or could not be completed safely."})
    finally:
        if connection is not None:
            connection.close()
