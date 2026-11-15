import json
import sqlite3
from pathlib import Path

import pytest

from src.data_seed import seed_database
from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import query_database


@pytest.fixture
def sample_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "operations.db"
    seed_database(path)
    monkeypatch.setenv("DATABASE_PATH", str(path))
    return path


def test_query_returns_rows_from_read_only_sample(sample_database: Path) -> None:
    result = json.loads(query_database("SELECT sku, quantity FROM inventory LIMIT 2"))
    assert len(result["rows"]) == 2
    with pytest.raises(sqlite3.OperationalError):
        sqlite3.connect(f"file:{sample_database}?mode=ro", uri=True).execute(
            "INSERT INTO customers VALUES (99, 'Bad', 'Nowhere')"
        )


def test_math_evaluates_supported_functions_and_operations() -> None:
    assert calculate_expression("sqrt(9) + 2 ** 3") == "11.0"
    assert calculate_expression("1 / 0").startswith("Error:")


def test_weather_rejects_empty_city_without_network() -> None:
    from src.server.tools.weather_tool import get_current_weather

    import asyncio

    result = json.loads(asyncio.run(get_current_weather(" ")))
    assert result == {"error": "Provide a city name of 1 to 100 characters."}
