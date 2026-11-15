import json
import sqlite3

import pytest

from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import query_database


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM customers",
        "DROP TABLE customers",
        "UPDATE customers SET city='X'",
        "ATTACH DATABASE '/tmp/other.db' AS other",
        "PRAGMA table_info(customers)",
        "SELECT load_extension('extension')",
        "SELECT randomblob(1000000)",
    ],
)
def test_sql_mutation_and_privileged_operations_are_denied(statement: str, tmp_path, monkeypatch) -> None:
    from src.data_seed import seed_database

    path = tmp_path / "sample.db"
    seed_database(path)
    monkeypatch.setenv("DATABASE_PATH", str(path))
    assert "error" in json.loads(query_database(statement))
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 10


def test_select_cannot_read_unapproved_schema_table(tmp_path, monkeypatch) -> None:
    from src.data_seed import seed_database

    path = tmp_path / "sample.db"
    seed_database(path)
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE secrets (value TEXT)")
    monkeypatch.setenv("DATABASE_PATH", str(path))
    assert "error" in json.loads(query_database("SELECT * FROM secrets"))


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('echo unsafe')",
        "open('/tmp/pwned', 'w')",
        "(1).__class__",
        "[1, 2, 3]",
        "2 ** 101",
    ],
)
def test_math_rejects_code_execution_and_unsupported_or_excessive_inputs(expression: str) -> None:
    assert calculate_expression(expression).startswith("Error:")
