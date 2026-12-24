"""High-level RAG API used by the MCP tools."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from rag.config import settings
from rag.embedder import BaseEmbedder, build_embedder
from rag.store import VectorStore

logger = logging.getLogger(__name__)

# Module-level singletons (lazy-initialised)
_embedder: BaseEmbedder | None = None
_store: VectorStore | None = None


def _get_embedder() -> BaseEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = build_embedder(
            model_name=settings.embedding_model,
            openai_api_key=settings.openai_api_key,
        )
    return _embedder


def _get_store() -> VectorStore:
    global _store
    if _store is None:
        embedder = _get_embedder()
        _store = VectorStore(
            index_dir=settings.index_dir,
            dim=embedder.dim,
        )
    return _store


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def rag_search(
    query: str,
    top_k: int = 5,
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Search the vector index for passages relevant to *query*.

    Returns a list of dicts: {doc_id, title, chunk_id, excerpt, score}
    Filters (optional, applied post-retrieval):
      - "doc_id": str  → restrict to a specific document
      - "title": str   → restrict to a specific title (substring match)
    """
    if not query.strip():
        return []

    embedder = _get_embedder()
    store = _get_store()

    vec = embedder.encode_one(query)
    results = store.search(vec, top_k=top_k * 2)  # over-fetch for filtering

    if filters:
        doc_id_filter = filters.get("doc_id")
        title_filter = filters.get("title", "").lower()

        filtered = []
        for r in results:
            if doc_id_filter and r["doc_id"] != doc_id_filter:
                continue
            if title_filter and title_filter not in r["title"].lower():
                continue
            filtered.append(r)
        results = filtered

    return results[:top_k]


def rag_get(doc_id: str, chunk_id: str) -> dict[str, Any] | None:
    """Retrieve a single chunk by exact (doc_id, chunk_id)."""
    store = _get_store()
    return store.get_chunk(doc_id=doc_id, chunk_id=chunk_id)


def warm_up() -> None:
    """Load the embedding model and the index ahead of the first search."""
    _get_store()


def is_index_empty() -> bool:
    store = _get_store()
    return store.total_chunks == 0
