"""
db_query tool – read-only SQL execution against the local SQLite database.

Security model:
  1. Allowlist: the statement must START with an allowed keyword.
  2. Blocklist: the statement must NOT contain any forbidden keyword.
  3. The SQLite connection is opened with uri=True + mode=ro (read-only).
"""

from __future__ import annotations

import logging
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from rag.config import settings

logger = logging.getLogger(__name__)

# ── Security ──────────────────────────────────────────────────────────────────

# Only these verbs may start a statement
_ALLOWED_STARTS: frozenset[str] = frozenset(
    {"SELECT", "WITH", "EXPLAIN", "PRAGMA"}
)

# These keywords must never appear anywhere in the SQL
_FORBIDDEN_KEYWORDS: frozenset[str] = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "CREATE",
        "ALTER",
        "REPLACE",
        "TRUNCATE",
        "ATTACH",
        "DETACH",
        "VACUUM",
        "REINDEX",
        "SAVEPOINT",
        "ROLLBACK",
        "COMMIT",
        "BEGIN",
        "GRANT",
        "REVOKE",
    }
)

# Word boundary regex for forbidden keywords
_FORBIDDEN_RE = re.compile(
    r"\b(" + "|".join(re.escape(kw) for kw in _FORBIDDEN_KEYWORDS) + r")\b",
    re.IGNORECASE,
)


def _validate_sql(sql: str) -> None:
    """Raise ValueError if *sql* is not a read-only statement."""
    stripped = sql.strip()
    if not stripped:
        raise ValueError("SQL statement is empty.")

    # Extract first token (handle comments / whitespace)
    first_token = re.split(r"\s+|;", stripped.lstrip("-/ \n\r\t"))[0].upper()
    if first_token not in _ALLOWED_STARTS:
        raise ValueError(
            f"Statement must start with one of {sorted(_ALLOWED_STARTS)}. "
            f"Got: {first_token!r}"
        )

    match = _FORBIDDEN_RE.search(stripped)
    if match:
        raise ValueError(
            f"Forbidden keyword detected in SQL: {match.group(0)!r}. "
            "Only read-only statements are allowed."
        )


def _get_connection(db_path: Path) -> sqlite3.Connection:
    """Open the database in strict read-only mode via URI."""
    uri = f"file:{db_path.resolve()}?mode=ro"
    return sqlite3.connect(uri, uri=True, check_same_thread=False)


# ── Tool implementation ───────────────────────────────────────────────────────

def db_query(
    sql: str,
    params: dict[str, Any] | list[Any] | None = None,
) -> dict[str, Any]:
    """
    Execute a read-only SQL query and return structured results.

    Parameters
    ----------
    sql:
        A SELECT / WITH / EXPLAIN / PRAGMA statement.
    params:
        Optional bind parameters.  Dict → named params (:name).
        List → positional params (?).

    Returns
    -------
    {
        "columns": [...],
        "rows": [[...], ...],
        "row_count": int,
        "elapsed_ms": float,
    }
    """
    _validate_sql(sql)

    db_path = settings.db_path
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found: {db_path}. "
            "Run scripts/setup_db.py to create the demo database."
        )

    logger.info("db_query: %s | params=%s", sql[:120], params)

    t0 = time.perf_counter()
    conn = _get_connection(db_path)
    try:
        cur = conn.cursor()
        if params is None:
            cur.execute(sql)
        elif isinstance(params, dict):
            cur.execute(sql, params)
        else:
            cur.execute(sql, params)

        columns = [desc[0] for desc in (cur.description or [])]
        rows = cur.fetchall()
    finally:
        conn.close()

    elapsed_ms = (time.perf_counter() - t0) * 1000

    result = {
        "columns": columns,
        "rows": [list(row) for row in rows],
        "row_count": len(rows),
        "elapsed_ms": round(elapsed_ms, 2),
    }
    logger.info(
        "db_query OK – %d row(s) in %.1f ms", result["row_count"], elapsed_ms
    )
    return result
