"""
MCP server entry point.

Run with:
    python -m mcp_server

This registers three tools:
    db_query    – read-only SQL
    rag_search  – semantic search over docs
    rag_get     – fetch exact chunk by id
"""

from __future__ import annotations

import logging
from typing import Any

import mcp.server.stdio
import mcp.types as types
from mcp.server import Server
from mcp.server.models import InitializationOptions

from mcp_server.db_tool import db_query as _db_query
from mcp_server.rag_tools import rag_get as _rag_get
from mcp_server.rag_tools import rag_search as _rag_search
from rag import retriever
from rag.config import configure_logging

configure_logging()
logger = logging.getLogger(__name__)

# ── Server instance ───────────────────────────────────────────────────────────

app = Server("mcp-rag-server")

# ── Tool definitions ──────────────────────────────────────────────────────────

@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="db_query",
            description=(
                "Execute a READ-ONLY SQL query against the local SQLite database. "
                "Supports SELECT, WITH (CTE), EXPLAIN, and PRAGMA. "
                "INSERT / UPDATE / DELETE / DDL are refused. "
                "Returns columns, rows, row_count, and elapsed_ms."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "A read-only SQL statement (SELECT / WITH / EXPLAIN / PRAGMA).",
                    },
                    "params": {
                        "type": ["object", "array", "null"],
                        "description": (
                            "Optional bind parameters. "
                            "Use a dict for named params (:name) or a list for positional (?)."
                        ),
                        "default": None,
                    },
                },
                "required": ["sql"],
            },
        ),
        types.Tool(
            name="rag_search",
            description=(
                "Search internal documents (procedures, policies, manuals) for passages "
                "relevant to a natural-language query. "
                "Returns doc_id, title, chunk_id, excerpt (≤300 chars), and similarity score. "
                "Always cite doc_id + chunk_id in your answer. "
                "If no results are returned, say so and ask for clarification."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural-language search query.",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Number of passages to return (1–20, default 5).",
                        "default": 5,
                        "minimum": 1,
                        "maximum": 20,
                    },
                    "filters": {
                        "type": ["object", "null"],
                        "description": (
                            "Optional filters: {\"doc_id\": \"...\", \"title\": \"...\"}. "
                            "\"title\" is a substring match."
                        ),
                        "default": None,
                    },
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="rag_get",
            description=(
                "Retrieve the full text of a specific document chunk for verbatim citation. "
                "Use doc_id and chunk_id from a prior rag_search result."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "doc_id": {
                        "type": "string",
                        "description": "Document identifier from rag_search.",
                    },
                    "chunk_id": {
                        "type": "string",
                        "description": "Chunk identifier from rag_search.",
                    },
                },
                "required": ["doc_id", "chunk_id"],
            },
        ),
    ]


# ── Tool dispatcher ───────────────────────────────────────────────────────────

@app.call_tool()
async def call_tool(
    name: str, arguments: dict[str, Any]
) -> list[types.TextContent]:
    logger.info("Tool called: %s | args=%s", name, arguments)

    try:
        if name == "db_query":
            result = _db_query(
                sql=arguments["sql"],
                params=arguments.get("params"),
            )

        elif name == "rag_search":
            result = _rag_search(
                query=arguments["query"],
                top_k=int(arguments.get("top_k", 5)),
                filters=arguments.get("filters"),
            )

        elif name == "rag_get":
            result = _rag_get(
                doc_id=arguments["doc_id"],
                chunk_id=arguments["chunk_id"],
            )

        else:
            raise ValueError(f"Unknown tool: {name!r}")

    except (ValueError, FileNotFoundError, KeyError) as exc:
        logger.warning("Tool %r raised expected error: %s", name, exc)
        import json

        return [
            types.TextContent(
                type="text",
                text=json.dumps({"error": str(exc)}, ensure_ascii=False),
            )
        ]

    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error in tool %r", name)
        import json

        return [
            types.TextContent(
                type="text",
                text=json.dumps(
                    {"error": f"Internal server error: {exc}"}, ensure_ascii=False
                ),
            )
        ]

    import json

    return [
        types.TextContent(
            type="text",
            text=json.dumps(result, ensure_ascii=False, default=str),
        )
    ]


# ── Main ──────────────────────────────────────────────────────────────────────

def _warm_up() -> None:
    """
    Load the search engine before the server starts listening on stdin.

    On Windows, importing the ML libraries while another thread is blocked
    reading stdin hangs until the next message arrives.
    """
    try:
        retriever.warm_up()
    except Exception:  # noqa: BLE001
        # db_query does not need the search engine: keep the server usable.
        logger.exception("Search engine could not be loaded at startup")


async def _main() -> None:
    logger.info("Starting MCP RAG Server (stdio transport)…")
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        logger.info("MCP server ready – waiting for messages.")
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options(),
        )


if __name__ == "__main__":
    import asyncio

    _warm_up()
    asyncio.run(_main())