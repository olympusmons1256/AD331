"""Create the deterministic sample operations database."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path


def seed_database(path: Path | None = None) -> None:
    """Create the sample schema and at least 20 related seed records."""
    target = path or Path(__file__).resolve().parents[1] / "data" / "enterprise_ops.db"
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS products (
                sku TEXT PRIMARY KEY, name TEXT NOT NULL, unit_price REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL,
                order_date TEXT NOT NULL, status TEXT NOT NULL,
                FOREIGN KEY(customer_id) REFERENCES customers(customer_id)
            );
            CREATE TABLE IF NOT EXISTS inventory (
                sku TEXT NOT NULL, warehouse_city TEXT NOT NULL, quantity INTEGER NOT NULL,
                PRIMARY KEY(sku, warehouse_city),
                FOREIGN KEY(sku) REFERENCES products(sku)
            );
            """
        )
        connection.execute("DELETE FROM inventory")
        connection.execute("DELETE FROM orders")
        connection.execute("DELETE FROM products")
        connection.execute("DELETE FROM customers")
        connection.executemany(
            "INSERT INTO customers VALUES (?, ?, ?)",
            [(i, f"Customer {i:02}", ["Seattle", "Portland", "Denver", "Austin", "Chicago"][i % 5])
             for i in range(1, 11)],
        )
        connection.executemany(
            "INSERT INTO products VALUES (?, ?, ?)",
            [(f"SKU-{90210 + i}", f"Operations Item {i:02}", 12.5 + i * 7.25) for i in range(10)],
        )
        connection.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?)",
            [(4490 + i, i + 1, f"2026-11-{(i % 28) + 1:02}", ["processing", "shipped", "pending"][i % 3])
             for i in range(10)],
        )
        connection.executemany(
            "INSERT INTO inventory VALUES (?, ?, ?)",
            [(f"SKU-{90210 + i}", ["Seattle", "Portland", "Denver", "Austin", "Chicago"][i % 5], 5 + i * 3)
             for i in range(10)],
        )


if __name__ == "__main__":
    seed_database(Path(os.environ["DATABASE_PATH"]) if os.getenv("DATABASE_PATH") else None)
