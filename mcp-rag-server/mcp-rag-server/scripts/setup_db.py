#!/usr/bin/env python3
"""
Create and populate the demo SQLite database at data/app.db.

Schema:
  products   (id, name, category, unit_price)
  customers  (id, name, country, segment)
  orders     (id, customer_id, order_date, status)
  order_items(id, order_id, product_id, quantity, unit_price)
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

# Ensure project root is on the path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from rag.config import configure_logging, settings  # noqa: E402

configure_logging()

import logging  # noqa: E402

logger = logging.getLogger(__name__)

DB_PATH = ROOT / settings.db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    category    TEXT    NOT NULL,
    unit_price  REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,
    country  TEXT NOT NULL,
    segment  TEXT NOT NULL   -- 'B2B' or 'B2C'
);

CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date  TEXT    NOT NULL,   -- ISO-8601 date
    status      TEXT    NOT NULL    -- 'completed', 'pending', 'cancelled'
);

CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY,
    order_id   INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity   INTEGER NOT NULL,
    unit_price REAL    NOT NULL     -- price at time of sale
);
"""

PRODUCTS = [
    (1, "Widget Pro",       "Electronics",  149.99),
    (2, "Widget Lite",      "Electronics",   79.99),
    (3, "Gadget X",         "Electronics",  299.00),
    (4, "Office Chair",     "Furniture",    399.00),
    (5, "Standing Desk",    "Furniture",    649.00),
    (6, "Notebook 200p",    "Stationery",     4.50),
    (7, "Ballpoint Set",    "Stationery",     8.99),
    (8, "Cloud Storage 1TB","Software",      99.00),
    (9, "Antivirus Suite",  "Software",      59.00),
    (10,"Premium Support",  "Services",     199.00),
]

CUSTOMERS = [
    (1, "Acme Corp",       "FR", "B2B"),
    (2, "Beta Industries", "DE", "B2B"),
    (3, "Gamma LLC",       "US", "B2B"),
    (4, "Alice Martin",    "FR", "B2C"),
    (5, "Bob Dupont",      "FR", "B2C"),
    (6, "Carla Rossi",     "IT", "B2C"),
    (7, "Delta SA",        "ES", "B2B"),
    (8, "Epsilon GmbH",    "DE", "B2B"),
]

# orders: (id, customer_id, order_date, status)
ORDERS = [
    # December previous year
    (101, 1, "2024-12-03", "completed"),
    (102, 2, "2024-12-10", "completed"),
    (103, 4, "2024-12-15", "completed"),
    (104, 5, "2024-12-22", "completed"),
    # January current year
    (105, 1, "2025-01-05", "completed"),
    (106, 3, "2025-01-12", "completed"),
    (107, 6, "2025-01-18", "completed"),
    (108, 7, "2025-01-25", "completed"),
    # February
    (109, 2, "2025-02-02", "completed"),
    (110, 8, "2025-02-14", "completed"),
    (111, 4, "2025-02-20", "completed"),
    (112, 1, "2025-02-28", "completed"),
    # March (partial)
    (113, 3, "2025-03-05", "completed"),
    (114, 5, "2025-03-08", "pending"),
    (115, 6, "2025-03-10", "cancelled"),
]

# order_items: (id, order_id, product_id, quantity, unit_price)
ORDER_ITEMS = [
    (1,  101, 1,  2, 149.99),
    (2,  101, 3,  1, 299.00),
    (3,  102, 4,  3, 399.00),
    (4,  102, 5,  1, 649.00),
    (5,  103, 2,  1,  79.99),
    (6,  103, 6, 10,   4.50),
    (7,  104, 7,  5,   8.99),
    (8,  105, 8,  5,  99.00),
    (9,  105, 9,  5,  59.00),
    (10, 105,10,  2, 199.00),
    (11, 106, 1,  1, 149.99),
    (12, 106, 3,  2, 299.00),
    (13, 107, 2,  2,  79.99),
    (14, 108, 4,  1, 399.00),
    (15, 109, 5,  2, 649.00),
    (16, 109, 8, 10,  99.00),
    (17, 110, 1,  5, 149.99),
    (18, 110, 9,  3,  59.00),
    (19, 111, 6, 20,   4.50),
    (20, 111, 7, 10,   8.99),
    (21, 112, 10, 1, 199.00),
    (22, 112, 3,  1, 299.00),
    (23, 113, 1,  3, 149.99),
    (24, 113, 2,  2,  79.99),
    (25, 114, 8,  2,  99.00),
    (26, 115, 4,  1, 399.00),
]


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT OR REPLACE INTO products VALUES (?,?,?,?)", PRODUCTS
        )
        conn.executemany(
            "INSERT OR REPLACE INTO customers VALUES (?,?,?,?)", CUSTOMERS
        )
        conn.executemany(
            "INSERT OR REPLACE INTO orders VALUES (?,?,?,?)", ORDERS
        )
        conn.executemany(
            "INSERT OR REPLACE INTO order_items VALUES (?,?,?,?,?)", ORDER_ITEMS
        )
        conn.commit()

        cur = conn.cursor()
        for table in ("products", "customers", "orders", "order_items"):
            cur.execute(f"SELECT COUNT(*) FROM {table}")  # noqa: S608
            count = cur.fetchone()[0]
            logger.info("Table %-15s → %d rows", table, count)

        logger.info("Demo database created at %s", DB_PATH)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
