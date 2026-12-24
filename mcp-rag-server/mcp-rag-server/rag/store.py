"""
Vector store: FAISS index for similarity search + SQLite for metadata.

Layout of *index_dir*:
  index.faiss       – FAISS flat-IP index
  meta.db           – SQLite table: chunks(chunk_id, doc_id, title, source_path, text, chunk_index)
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import faiss  # type: ignore
import numpy as np

from rag.chunker import Chunk

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    rowid       INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_id    TEXT NOT NULL UNIQUE,
    doc_id      TEXT NOT NULL,
    title       TEXT NOT NULL,
    source_path TEXT NOT NULL,
    text        TEXT NOT NULL,
    chunk_index INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_doc_id    ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunk_id  ON chunks(chunk_id);
"""


class VectorStore:
    """Persist and query chunk embeddings."""

    def __init__(self, index_dir: Path, dim: int) -> None:
        self._dir = index_dir
        self._dim = dim
        self._dir.mkdir(parents=True, exist_ok=True)

        self._faiss_path = self._dir / "index.faiss"
        self._meta_path = self._dir / "meta.db"

        self._index: faiss.Index = self._load_or_create_index()
        self._conn: sqlite3.Connection = self._open_db()

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _load_or_create_index(self) -> faiss.Index:
        if self._faiss_path.exists():
            logger.info("Loading existing FAISS index from %s", self._faiss_path)
            index = faiss.read_index(str(self._faiss_path))
            logger.info("FAISS index loaded – %d vectors", index.ntotal)
            return index
        logger.info("Creating new FAISS flat-IP index (dim=%d)", self._dim)
        return faiss.IndexFlatIP(self._dim)  # inner-product = cosine on L2-normed vecs

    def _open_db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._meta_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.executescript(_SCHEMA)
        conn.commit()
        return conn

    # ── Write ─────────────────────────────────────────────────────────────────

    def add_chunks(self, chunks: list[Chunk], embeddings: np.ndarray) -> None:
        """Add *chunks* and their *embeddings* to the store."""
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")

        # Filter already-indexed chunks (idempotent re-ingestion)
        new_chunks: list[Chunk] = []
        new_vecs: list[np.ndarray] = []

        cur = self._conn.cursor()
        for chunk, vec in zip(chunks, embeddings):
            cur.execute(
                "SELECT rowid FROM chunks WHERE chunk_id = ?", (chunk.chunk_id,)
            )
            if cur.fetchone() is None:
                new_chunks.append(chunk)
                new_vecs.append(vec)

        if not new_chunks:
            logger.info("All chunks already indexed – nothing to add.")
            return

        # Insert metadata rows first so rowids match FAISS positions
        cur.executemany(
            """
            INSERT INTO chunks (chunk_id, doc_id, title, source_path, text, chunk_index)
            VALUES (:chunk_id, :doc_id, :title, :source_path, :text, :chunk_index)
            """,
            [
                {
                    "chunk_id": c.chunk_id,
                    "doc_id": c.doc_id,
                    "title": c.title,
                    "source_path": c.source_path,
                    "text": c.text,
                    "chunk_index": c.chunk_index,
                }
                for c in new_chunks
            ],
        )
        self._conn.commit()

        # Add vectors to FAISS
        mat = np.stack(new_vecs).astype(np.float32)
        self._index.add(mat)

        self.save()
        logger.info("Added %d new chunks to the store.", len(new_chunks))

    def save(self) -> None:
        faiss.write_index(self._index, str(self._faiss_path))
        logger.debug("FAISS index saved to %s", self._faiss_path)

    def clear(self) -> None:
        """Remove all data (useful for re-ingestion from scratch)."""
        self._index.reset()
        self._conn.execute("DELETE FROM chunks")
        # Restart rowids at 1: search() maps FAISS position N to rowid N + 1.
        self._conn.execute("DELETE FROM sqlite_sequence WHERE name = 'chunks'")
        self._conn.commit()
        self.save()
        logger.info("Store cleared.")

    # ── Read ──────────────────────────────────────────────────────────────────

    def search(
        self,
        query_vec: np.ndarray,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Return up to *top_k* chunks most similar to *query_vec*.

        Each result: {doc_id, chunk_id, title, excerpt, score}
        """
        if self._index.ntotal == 0:
            logger.warning("FAISS index is empty – no results.")
            return []

        top_k = min(top_k, self._index.ntotal)
        q = query_vec.reshape(1, -1).astype(np.float32)
        scores, faiss_ids = self._index.search(q, top_k)

        results: list[dict[str, Any]] = []
        cur = self._conn.cursor()

        for score, fid in zip(scores[0], faiss_ids[0]):
            if fid < 0:
                continue  # FAISS padding

            # FAISS rowid is 0-based; SQLite AUTOINCREMENT rowid is 1-based
            cur.execute(
                "SELECT chunk_id, doc_id, title, text FROM chunks WHERE rowid = ?",
                (int(fid) + 1,),
            )
            row = cur.fetchone()
            if row is None:
                logger.warning("FAISS id %d has no matching metadata row.", fid)
                continue

            text = row["text"]
            excerpt = text[:297] + "…" if len(text) > 300 else text

            results.append(
                {
                    "doc_id": row["doc_id"],
                    "chunk_id": row["chunk_id"],
                    "title": row["title"],
                    "excerpt": excerpt,
                    "score": float(score),
                }
            )

        return results

    def get_chunk(self, doc_id: str, chunk_id: str) -> dict[str, Any] | None:
        """Retrieve full chunk content by (doc_id, chunk_id)."""
        cur = self._conn.cursor()
        cur.execute(
            "SELECT chunk_id, doc_id, title, text FROM chunks "
            "WHERE doc_id = ? AND chunk_id = ?",
            (doc_id, chunk_id),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return {
            "doc_id": row["doc_id"],
            "chunk_id": row["chunk_id"],
            "title": row["title"],
            "content": row["text"],
        }

    @property
    def total_chunks(self) -> int:
        cur = self._conn.cursor()
        cur.execute("SELECT COUNT(*) FROM chunks")
        return cur.fetchone()[0]
