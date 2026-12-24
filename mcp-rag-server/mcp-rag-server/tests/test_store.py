"""Unit tests for rag.store (VectorStore)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from rag.chunker import Chunk
from rag.store import VectorStore

DIM = 16  # small dim for fast tests


def _fake_chunk(i: int, doc_id: str = "doc1") -> Chunk:
    return Chunk(
        doc_id=doc_id,
        chunk_id=f"chunk{i}",
        title="Test Doc",
        source_path=f"/fake/{doc_id}.txt",
        text=f"This is test chunk number {i}. " * 10,
        chunk_index=i,
        char_start=i * 100,
        char_end=(i + 1) * 100,
    )


def _random_vec(dim: int = DIM) -> np.ndarray:
    v = np.random.randn(dim).astype(np.float32)
    return v / np.linalg.norm(v)


@pytest.fixture()
def store(tmp_path: Path) -> VectorStore:
    return VectorStore(index_dir=tmp_path / "index", dim=DIM)


class TestVectorStore:
    def test_empty_store(self, store: VectorStore):
        assert store.total_chunks == 0

    def test_add_and_search(self, store: VectorStore):
        chunks = [_fake_chunk(i) for i in range(5)]
        vecs = np.stack([_random_vec() for _ in range(5)])
        store.add_chunks(chunks, vecs)
        assert store.total_chunks == 5

        results = store.search(vecs[0], top_k=3)
        assert len(results) <= 3
        assert all("doc_id" in r for r in results)
        assert all("chunk_id" in r for r in results)
        assert all("excerpt" in r for r in results)

    def test_excerpt_max_300(self, store: VectorStore):
        chunk = _fake_chunk(0)
        chunk = Chunk(**{**chunk.__dict__, "text": "word " * 200})
        store.add_chunks([chunk], np.stack([_random_vec()]))
        results = store.search(_random_vec(), top_k=1)
        assert len(results) == 1
        assert len(results[0]["excerpt"]) <= 300

    def test_idempotent_add(self, store: VectorStore):
        chunks = [_fake_chunk(0)]
        vecs = np.stack([_random_vec()])
        store.add_chunks(chunks, vecs)
        store.add_chunks(chunks, vecs)  # second add should be no-op
        assert store.total_chunks == 1

    def test_get_chunk(self, store: VectorStore):
        chunk = _fake_chunk(42, doc_id="docX")
        vec = _random_vec()
        store.add_chunks([chunk], np.stack([vec]))

        result = store.get_chunk("docX", "chunk42")
        assert result is not None
        assert result["doc_id"] == "docX"
        assert result["chunk_id"] == "chunk42"
        assert "content" in result

    def test_get_chunk_not_found(self, store: VectorStore):
        assert store.get_chunk("no_doc", "no_chunk") is None

    def test_clear(self, store: VectorStore):
        chunks = [_fake_chunk(i) for i in range(3)]
        vecs = np.stack([_random_vec() for _ in range(3)])
        store.add_chunks(chunks, vecs)
        assert store.total_chunks == 3
        store.clear()
        assert store.total_chunks == 0
        assert store.search(_random_vec(), top_k=5) == []

    def test_search_after_clear_and_reingest(self, store: VectorStore):
        """Regression: `ingest_docs.py --reset` left the index unsearchable."""
        chunks = [_fake_chunk(i) for i in range(3)]
        vecs = np.eye(3, DIM, dtype=np.float32)
        store.add_chunks(chunks, vecs)
        store.clear()
        store.add_chunks(chunks, vecs)

        for i in range(3):
            results = store.search(vecs[i], top_k=1)
            assert [r["chunk_id"] for r in results] == [f"chunk{i}"]

    def test_persist_and_reload(self, tmp_path: Path):
        """Index persists across VectorStore instances."""
        index_dir = tmp_path / "persistent_index"
        store1 = VectorStore(index_dir=index_dir, dim=DIM)
        chunks = [_fake_chunk(i) for i in range(4)]
        vecs = np.stack([_random_vec() for _ in range(4)])
        store1.add_chunks(chunks, vecs)

        # Reload from disk
        store2 = VectorStore(index_dir=index_dir, dim=DIM)
        assert store2.total_chunks == 4
