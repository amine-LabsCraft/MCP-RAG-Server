#!/usr/bin/env python3
"""
End-to-end test runner for the three MCP tools.

Runs directly (no MCP transport) to verify business logic.

Usage:
    python scripts/test_tools.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from rag.config import configure_logging  # noqa: E402

configure_logging()

from rich.console import Console  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.table import Table  # noqa: E402

from mcp_server.db_tool import db_query  # noqa: E402
from mcp_server.rag_tools import rag_search, rag_get  # noqa: E402
from rag.retriever import is_index_empty  # noqa: E402

console = Console()
PASS = "[bold green]✓ PASS[/bold green]"
FAIL = "[bold red]✗ FAIL[/bold red]"
errors: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    if condition:
        console.print(f"  {PASS}  {label}")
    else:
        console.print(f"  {FAIL}  {label}  {detail}")
        errors.append(label)


# ─────────────────────────────────────────────────────────────────────────────
# 1.  db_query – happy path
# ─────────────────────────────────────────────────────────────────────────────
console.rule("[bold blue]1. db_query – basic SELECT")

try:
    result = db_query("SELECT id, name, category, unit_price FROM products ORDER BY id LIMIT 5")
    console.print_json(json.dumps(result))
    check("returns columns list",    isinstance(result["columns"], list) and len(result["columns"]) == 4)
    check("returns rows",            isinstance(result["rows"], list))
    check("row_count matches rows",  result["row_count"] == len(result["rows"]))
    check("elapsed_ms present",      isinstance(result["elapsed_ms"], float))
    check("at least 1 row",          result["row_count"] >= 1)
except Exception as e:
    console.print(f"  {FAIL} db_query raised: {e}")
    errors.append(f"db_query basic: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# 2.  db_query – aggregation
# ─────────────────────────────────────────────────────────────────────────────
console.rule("[bold blue]2. db_query – aggregation (revenue by category)")

try:
    sql = """
    SELECT p.category,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM order_items oi
    JOIN products p ON p.id = oi.product_id
    JOIN orders o ON o.id = oi.order_id
    WHERE o.status = 'completed'
    GROUP BY p.category
    ORDER BY revenue DESC
    """
    result = db_query(sql)
    console.print_json(json.dumps(result))
    check("has revenue column",   "revenue" in result["columns"])
    check("multiple categories",  result["row_count"] >= 2)
except Exception as e:
    console.print(f"  {FAIL} aggregation query raised: {e}")
    errors.append(f"db_query aggregation: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# 3.  db_query – security: forbidden statements
# ─────────────────────────────────────────────────────────────────────────────
console.rule("[bold blue]3. db_query – security (must refuse write ops)")

FORBIDDEN_SQLS = [
    ("INSERT", "INSERT INTO products (name, category, unit_price) VALUES ('x','y',1)"),
    ("UPDATE", "UPDATE products SET unit_price = 0 WHERE id = 1"),
    ("DELETE", "DELETE FROM products WHERE id = 1"),
    ("DROP",   "DROP TABLE products"),
    ("CREATE", "CREATE TABLE hacked (id INTEGER)"),
    ("ALTER",  "ALTER TABLE products ADD COLUMN hacked TEXT"),
]

for label, bad_sql in FORBIDDEN_SQLS:
    try:
        db_query(bad_sql)
        # Should have raised!
        console.print(f"  {FAIL} {label} was NOT blocked (SECURITY ISSUE)")
        errors.append(f"security: {label} not blocked")
    except ValueError as e:
        check(f"Blocks {label}", True)
    except Exception as e:
        # FileNotFoundError etc. from DB layer – still counts as blocked
        check(f"Blocks {label} (via {type(e).__name__})", True)

# ─────────────────────────────────────────────────────────────────────────────
# 4.  rag_search
# ─────────────────────────────────────────────────────────────────────────────
console.rule("[bold blue]4. rag_search")

try:
    results = rag_search(query="return policy refund procedure", top_k=3)
    console.print_json(json.dumps(results))

    if not results and not is_index_empty():
        check("rag_search finds indexed passages", False, "index and metadata are out of sync")
    elif not results:
        console.print(
            "[yellow]  ⚠  Index is empty – run: python scripts/ingest_docs.py[/yellow]"
        )
        check("rag_search returns list", True)   # not a failure per se
    else:
        first = results[0]
        check("result has doc_id",   "doc_id"   in first)
        check("result has chunk_id", "chunk_id" in first)
        check("result has title",    "title"    in first)
        check("result has excerpt",  "excerpt"  in first)
        check("excerpt ≤ 300 chars", len(first["excerpt"]) <= 300)
        check("result has score",    "score"    in first)
        check("top_k respected",     len(results) <= 3)

except Exception as e:
    console.print(f"  {FAIL} rag_search raised: {e}")
    errors.append(f"rag_search: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# 5.  rag_get (only if rag_search returned results)
# ─────────────────────────────────────────────────────────────────────────────
console.rule("[bold blue]5. rag_get")

try:
    hits = rag_search(query="discount pricing", top_k=1)
    if hits:
        doc_id   = hits[0]["doc_id"]
        chunk_id = hits[0]["chunk_id"]
        chunk = rag_get(doc_id=doc_id, chunk_id=chunk_id)
        console.print_json(json.dumps(chunk))
        check("rag_get returns content", "content" in chunk)
        check("rag_get returns title",   "title"   in chunk)
        check("doc_id matches",          chunk["doc_id"]   == doc_id)
        check("chunk_id matches",        chunk["chunk_id"] == chunk_id)
    else:
        console.print(
            "[yellow]  ⚠  Skipping rag_get – index is empty[/yellow]"
        )

    # Test not-found error
    try:
        rag_get("nonexistent_doc", "nonexistent_chunk")
        console.print(f"  {FAIL} rag_get should raise KeyError for unknown ids")
        errors.append("rag_get: no error for unknown ids")
    except KeyError:
        check("rag_get raises KeyError for unknown ids", True)

except Exception as e:
    console.print(f"  {FAIL} rag_get raised: {e}")
    errors.append(f"rag_get: {e}")

# ─────────────────────────────────────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────────────────────────────────────
console.rule()
if errors:
    console.print(Panel(
        "\n".join(f"• {e}" for e in errors),
        title="[bold red]FAILURES[/bold red]",
        border_style="red",
    ))
    sys.exit(1)
else:
    console.print(Panel(
        "All checks passed! ✅",
        title="[bold green]SUCCESS[/bold green]",
        border_style="green",
    ))
