"""Parse .txt / .md files and split them into overlapping chunks."""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    """One text chunk extracted from a document."""

    doc_id: str          # stable hash of the file path
    chunk_id: str        # stable hash of (doc_id + chunk index)
    title: str           # document filename (without extension)
    source_path: str     # path relative to the documents folder
    text: str            # full chunk text
    chunk_index: int     # 0-based position in document
    char_start: int      # character offset in original document
    char_end: int        # character offset in original document

    @property
    def excerpt(self) -> str:
        """Return up to 300 chars, trimmed cleanly."""
        txt = self.text.strip()
        if len(txt) <= 300:
            return txt
        # Cut at word boundary
        cut = txt[:297]
        last_space = cut.rfind(" ")
        return (cut[:last_space] if last_space > 200 else cut) + "…"


def _stable_id(value: str) -> str:
    """Short, stable, URL-safe identifier from any string."""
    return hashlib.sha1(value.encode()).hexdigest()[:16]


def _clean_text(raw: str) -> str:
    """Normalise whitespace while preserving paragraph breaks."""
    # Collapse runs of blank lines to a single blank line
    text = re.sub(r"\n{3,}", "\n\n", raw)
    # Strip trailing spaces on each line
    text = "\n".join(line.rstrip() for line in text.splitlines())
    return text.strip()


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> list[tuple[int, int]]:
    """
    Return (start, end) character offsets for each chunk.

    Strategy: split on paragraph boundaries when possible, fall back to
    character slicing to respect chunk_size.
    """
    text_len = len(text)
    if text_len == 0:
        return []

    offsets: list[tuple[int, int]] = []
    start = 0

    while start < text_len:
        end = min(start + chunk_size, text_len)

        if end < text_len:
            # Try to break at a paragraph boundary within the last 20% of chunk
            search_start = start + int(chunk_size * 0.8)
            paragraph_break = text.rfind("\n\n", search_start, end)
            if paragraph_break != -1:
                end = paragraph_break + 2  # include the newlines
            else:
                # Fall back to last sentence end
                sentence_break = max(
                    text.rfind(". ", search_start, end),
                    text.rfind(".\n", search_start, end),
                )
                if sentence_break != -1:
                    end = sentence_break + 1

        offsets.append((start, end))

        if end >= text_len:
            break

        # Next chunk starts with overlap
        start = max(start + 1, end - overlap)

    return offsets


def parse_file(
    path: Path,
    chunk_size: int = 1000,
    overlap: int = 150,
    root: Path | None = None,
) -> list[Chunk]:
    """
    Read a .txt or .md file and return all its chunks.

    With *root*, the path is stored relative to it: identifiers are then the
    same on every computer, and the index keeps no personal folder name.
    """
    source = path.relative_to(root).as_posix() if root else str(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    text = _clean_text(raw)

    if not text:
        logger.warning("Empty file skipped: %s", path)
        return []

    doc_id = _stable_id(source)
    title = path.stem.replace("_", " ").replace("-", " ").title()

    offsets = chunk_text(text, chunk_size=chunk_size, overlap=overlap)
    chunks: list[Chunk] = []

    for idx, (start, end) in enumerate(offsets):
        chunk_text_slice = text[start:end].strip()
        if not chunk_text_slice:
            continue

        chunk_id = _stable_id(f"{doc_id}:{idx}")
        chunks.append(
            Chunk(
                doc_id=doc_id,
                chunk_id=chunk_id,
                title=title,
                source_path=source,
                text=chunk_text_slice,
                chunk_index=idx,
                char_start=start,
                char_end=end,
            )
        )

    logger.debug("Parsed %d chunks from %s", len(chunks), path.name)
    return chunks


def parse_directory(
    docs_dir: Path,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> list[Chunk]:
    """Recursively parse all .txt and .md files in *docs_dir*."""
    all_chunks: list[Chunk] = []
    patterns = ("**/*.txt", "**/*.md")

    files: list[Path] = []
    for pattern in patterns:
        files.extend(docs_dir.glob(pattern))

    files = sorted(set(files))  # stable order, dedup

    if not files:
        logger.warning("No .txt / .md files found in %s", docs_dir)
        return []

    for file_path in files:
        try:
            chunks = parse_file(
                file_path, chunk_size=chunk_size, overlap=overlap, root=docs_dir
            )
            all_chunks.extend(chunks)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to parse %s: %s", file_path, exc)

    logger.info(
        "Parsed %d files → %d chunks total", len(files), len(all_chunks)
    )
    return all_chunks
