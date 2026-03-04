"""
RAG tools exposed over MCP:
  - rag_search(query, top_k, filters) → list of passage results
  - rag_get(doc_id, chunk_id)         → full passage content
"""

from __future__ import annotations

import logging
from typing import Any

from rag import retriever

logger = logging.getLogger(__name__)


def rag_search(
    query: str,
    top_k: int = 5,
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Search internal documents for passages relevant to *query*.

    Parameters
    ----------
    query:   Natural language search string.
    top_k:   Maximum number of passages to return (default 5, max 20).
    filters: Optional dict with keys:
               - "doc_id"  (str) – restrict to one document
               - "title"   (str) – substring match on document title

    Returns
    -------
    List of dicts, each containing:
      {
        "doc_id":   str,   # stable document identifier
        "title":    str,   # human-readable document title
        "chunk_id": str,   # stable chunk identifier
        "excerpt":  str,   # ≤ 300 chars preview
        "score":    float  # cosine similarity (0–1)
      }

    If the index is empty, returns an empty list and logs a warning.
    """
    if retriever.is_index_empty():
        logger.warning(
            "rag_search called but the index is empty. "
            "Run: python scripts/ingest_docs.py"
        )
        return []

    top_k = max(1, min(top_k, 20))
    results = retriever.rag_search(query=query, top_k=top_k, filters=filters)

    logger.info(
        "rag_search query=%r top_k=%d → %d result(s)", query, top_k, len(results)
    )
    return results


def rag_get(doc_id: str, chunk_id: str) -> dict[str, Any]:
    """
    Retrieve a single passage by its exact identifiers (for citations).

    Parameters
    ----------
    doc_id:   Document identifier from a previous rag_search result.
    chunk_id: Chunk identifier from a previous rag_search result.

    Returns
    -------
    {
      "doc_id":   str,
      "chunk_id": str,
      "title":    str,
      "content":  str   # full chunk text
    }

    Raises KeyError if (doc_id, chunk_id) is not found.
    """
    result = retriever.rag_get(doc_id=doc_id, chunk_id=chunk_id)
    if result is None:
        raise KeyError(
            f"Chunk not found: doc_id={doc_id!r}, chunk_id={chunk_id!r}. "
            "Use rag_search first to get valid identifiers."
        )
    logger.info("rag_get doc_id=%r chunk_id=%r OK", doc_id, chunk_id)
    return result
