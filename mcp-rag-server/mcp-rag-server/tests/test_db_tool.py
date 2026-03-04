"""Unit tests for mcp_server.db_tool."""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from mcp_server.db_tool import _validate_sql, db_query


# ─────────────────────────────────────────────────────────────────────────────
# _validate_sql – pure unit tests (no DB needed)
# ─────────────────────────────────────────────────────────────────────────────

class TestValidateSql:
    def test_select_allowed(self):
        _validate_sql("SELECT * FROM products")  # must not raise

    def test_select_with_whitespace(self):
        _validate_sql("  \n  SELECT id FROM orders  ")

    def test_with_cte_allowed(self):
        _validate_sql("WITH t AS (SELECT 1) SELECT * FROM t")

    def test_explain_allowed(self):
        _validate_sql("EXPLAIN SELECT * FROM products")

    def test_pragma_allowed(self):
        _validate_sql("PRAGMA table_info(products)")

    def test_insert_blocked(self):
        with pytest.raises(ValueError, match="INSERT"):
            _validate_sql("INSERT INTO products VALUES (1,'x','y',1)")

    def test_update_blocked(self):
        with pytest.raises(ValueError, match="UPDATE"):
            _validate_sql("UPDATE products SET unit_price=0 WHERE id=1")

    def test_delete_blocked(self):
        with pytest.raises(ValueError, match="DELETE"):
            _validate_sql("DELETE FROM products")

    def test_drop_blocked(self):
        with pytest.raises(ValueError, match="DROP"):
            _validate_sql("DROP TABLE products")

    def test_create_blocked(self):
        with pytest.raises(ValueError, match="CREATE"):
            _validate_sql("CREATE TABLE t (id INTEGER)")

    def test_alter_blocked(self):
        with pytest.raises(ValueError, match="ALTER"):
            _validate_sql("ALTER TABLE products ADD COLUMN x TEXT")

    def test_hidden_insert_in_select_blocked(self):
        """Embedding a forbidden keyword inside a valid-looking SELECT."""
        with pytest.raises(ValueError):
            _validate_sql("SELECT 1; INSERT INTO products VALUES (1,'x','y',1)")

    def test_empty_sql_blocked(self):
        with pytest.raises(ValueError, match="empty"):
            _validate_sql("")

    def test_case_insensitive_block(self):
        with pytest.raises(ValueError):
            _validate_sql("insert into products values (1,'x','y',1)")

    def test_uppercase_select(self):
        _validate_sql("SELECT COUNT(*) FROM orders")


# ─────────────────────────────────────────────────────────────────────────────
# db_query – integration tests with a temp SQLite DB
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def temp_db(tmp_path: Path):
    """Create a minimal SQLite DB and patch settings.db_path."""
    db_file = tmp_path / "test.db"
    conn = sqlite3.connect(db_file)
    conn.executescript("""
        CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT, price REAL);
        INSERT INTO items VALUES (1, 'Alpha', 10.0);
        INSERT INTO items VALUES (2, 'Beta',  20.0);
        INSERT INTO items VALUES (3, 'Gamma', 30.0);
    """)
    conn.close()

    with patch("mcp_server.db_tool.settings") as mock_settings:
        mock_settings.db_path = db_file
        yield db_file


class TestDbQuery:
    def test_basic_select(self, temp_db):
        result = db_query("SELECT * FROM items ORDER BY id")
        assert result["columns"] == ["id", "name", "price"]
        assert result["row_count"] == 3
        assert result["rows"][0] == [1, "Alpha", 10.0]

    def test_row_count_matches_rows(self, temp_db):
        result = db_query("SELECT * FROM items")
        assert result["row_count"] == len(result["rows"])

    def test_elapsed_ms_present(self, temp_db):
        result = db_query("SELECT 1")
        assert isinstance(result["elapsed_ms"], float)
        assert result["elapsed_ms"] >= 0

    def test_aggregation(self, temp_db):
        result = db_query("SELECT SUM(price) AS total FROM items")
        assert result["columns"] == ["total"]
        assert result["rows"][0][0] == pytest.approx(60.0)

    def test_named_params(self, temp_db):
        result = db_query(
            "SELECT name FROM items WHERE price > :min_price",
            params={"min_price": 15.0},
        )
        assert result["row_count"] == 2

    def test_no_rows(self, temp_db):
        result = db_query("SELECT * FROM items WHERE id = 999")
        assert result["row_count"] == 0
        assert result["rows"] == []

    def test_write_blocked_by_validate(self, temp_db):
        with pytest.raises(ValueError):
            db_query("INSERT INTO items VALUES (4, 'Delta', 40.0)")

    def test_db_not_found_raises(self, tmp_path):
        with patch("mcp_server.db_tool.settings") as mock_settings:
            mock_settings.db_path = tmp_path / "nonexistent.db"
            with pytest.raises(FileNotFoundError):
                db_query("SELECT 1")
