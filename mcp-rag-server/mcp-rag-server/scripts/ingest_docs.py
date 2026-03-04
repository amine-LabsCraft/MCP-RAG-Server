#!/usr/bin/env python3
"""
Ingest all .txt and .md files from docs/ into the vector index.

Usage:
    python scripts/ingest_docs.py [--reset]

Options:
    --reset   Clear the existing index before ingesting.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from rag.config import configure_logging, settings  # noqa: E402
from rag.chunker import parse_directory  # noqa: E402
from rag.embedder import build_embedder  # noqa: E402
from rag.store import VectorStore  # noqa: E402

configure_logging()
logger = logging.getLogger(__name__)


def main(reset: bool = False) -> None:
    docs_dir = ROOT / settings.docs_dir
    index_dir = ROOT / settings.index_dir

    if not docs_dir.exists():
        logger.error("docs/ directory not found: %s", docs_dir)
        sys.exit(1)

    logger.info("=== Ingestion pipeline starting ===")
    logger.info("docs_dir   : %s", docs_dir)
    logger.info("index_dir  : %s", index_dir)
    logger.info("model      : %s", settings.embedding_model)
    logger.info("chunk_size : %d | overlap: %d", settings.chunk_size, settings.chunk_overlap)

    # 1. Parse documents → chunks
    logger.info("Step 1/3 – Parsing documents…")
    chunks = parse_directory(
        docs_dir=docs_dir,
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    if not chunks:
        logger.warning("No chunks produced. Check that docs/ contains .txt or .md files.")
        sys.exit(0)

    logger.info("Produced %d chunks from %d unique docs.",
                len(chunks),
                len({c.doc_id for c in chunks}))

    # 2. Embed chunks
    logger.info("Step 2/3 – Embedding chunks (this may take a moment)…")
    embedder = build_embedder(
        model_name=settings.embedding_model,
        openai_api_key=settings.openai_api_key,
    )
    texts = [c.text for c in chunks]
    embeddings = embedder.encode(texts)
    logger.info("Embedded %d vectors (dim=%d).", len(embeddings), embedder.dim)

    # 3. Store in FAISS + SQLite
    logger.info("Step 3/3 – Storing in vector index…")
    store = VectorStore(index_dir=index_dir, dim=embedder.dim)

    if reset:
        logger.warning("--reset flag set: clearing existing index.")
        store.clear()

    store.add_chunks(chunks, embeddings)

    total = store.total_chunks
    logger.info("=== Ingestion complete – index contains %d chunks ===", total)
    print(f"\n✅  Ingested {len(chunks)} chunks  |  Index total: {total} chunks\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest docs into the RAG index.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear the existing index before ingesting.",
    )
    args = parser.parse_args()
    main(reset=args.reset)
