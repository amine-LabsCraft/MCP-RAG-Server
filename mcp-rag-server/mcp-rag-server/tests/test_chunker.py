"""Unit tests for rag.chunker."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from rag.chunker import Chunk, _clean_text, chunk_text, parse_file, parse_directory


class TestCleanText:
    def test_collapses_extra_blank_lines(self):
        raw = "a\n\n\n\nb"
        assert _clean_text(raw) == "a\n\nb"

    def test_strips_trailing_spaces(self):
        raw = "hello   \nworld   "
        cleaned = _clean_text(raw)
        assert "   " not in cleaned

    def test_empty_string(self):
        assert _clean_text("") == ""


class TestChunkText:
    def test_short_text_single_chunk(self):
        text = "Hello world"
        offsets = chunk_text(text, chunk_size=1000, overlap=100)
        assert len(offsets) == 1
        assert offsets[0] == (0, len(text))

    def test_empty_text(self):
        assert chunk_text("", chunk_size=1000, overlap=100) == []

    def test_multiple_chunks(self):
        text = "A" * 3000
        offsets = chunk_text(text, chunk_size=1000, overlap=150)
        assert len(offsets) > 1

    def test_overlap_respected(self):
        text = "word " * 500  # 2500 chars
        offsets = chunk_text(text, chunk_size=1000, overlap=150)
        for i in range(1, len(offsets)):
            prev_end = offsets[i - 1][1]
            curr_start = offsets[i][0]
            # Current chunk should start before previous end (overlap)
            assert curr_start < prev_end, "No overlap detected"

    def test_chunk_size_not_exceeded(self):
        text = "x " * 2000
        offsets = chunk_text(text, chunk_size=800, overlap=100)
        for start, end in offsets:
            assert (end - start) <= 900, f"Chunk too large: {end - start}"


class TestParseFile:
    def test_basic_txt(self, tmp_path: Path):
        f = tmp_path / "sample.txt"
        f.write_text("Hello world. " * 100, encoding="utf-8")
        chunks = parse_file(f, chunk_size=500, overlap=50)
        assert len(chunks) >= 1
        for c in chunks:
            assert isinstance(c, Chunk)
            assert c.doc_id
            assert c.chunk_id
            assert c.text

    def test_basic_md(self, tmp_path: Path):
        f = tmp_path / "sample.md"
        f.write_text("# Title\n\nParagraph one.\n\nParagraph two.\n" * 30, encoding="utf-8")
        chunks = parse_file(f, chunk_size=500, overlap=50)
        assert len(chunks) >= 1

    def test_empty_file_returns_empty(self, tmp_path: Path):
        f = tmp_path / "empty.txt"
        f.write_text("", encoding="utf-8")
        chunks = parse_file(f)
        assert chunks == []

    def test_doc_id_stable(self, tmp_path: Path):
        f = tmp_path / "stable.txt"
        f.write_text("Content " * 200, encoding="utf-8")
        c1 = parse_file(f)
        c2 = parse_file(f)
        assert [c.doc_id for c in c1] == [c.doc_id for c in c2]
        assert [c.chunk_id for c in c1] == [c.chunk_id for c in c2]

    def test_excerpt_max_300(self, tmp_path: Path):
        f = tmp_path / "long.txt"
        f.write_text("word " * 500, encoding="utf-8")
        chunks = parse_file(f)
        for c in chunks:
            assert len(c.excerpt) <= 300


class TestParseDirectory:
    def test_finds_txt_and_md(self, tmp_path: Path):
        (tmp_path / "a.txt").write_text("content " * 200, encoding="utf-8")
        (tmp_path / "b.md").write_text("# Header\n\ncontent " * 200, encoding="utf-8")
        (tmp_path / "c.pdf").write_text("ignored", encoding="utf-8")

        chunks = parse_directory(tmp_path, chunk_size=500, overlap=50)
        doc_ids = {c.doc_id for c in chunks}
        assert len(doc_ids) == 2  # pdf ignored

    def test_empty_directory(self, tmp_path: Path):
        chunks = parse_directory(tmp_path)
        assert chunks == []


class TestPortableIndex:
    """The index must not depend on where the project is stored."""

    @staticmethod
    def _docs(folder: Path) -> Path:
        docs = folder / "docs"
        (docs / "rh").mkdir(parents=True)
        (docs / "retours.md").write_text("Retour sous 14 jours.", encoding="utf-8")
        (docs / "rh" / "conges.txt").write_text("25 jours par an.", encoding="utf-8")
        return docs

    def test_source_path_is_relative(self, tmp_path: Path):
        chunks = parse_directory(self._docs(tmp_path))
        assert sorted(c.source_path for c in chunks) == ["retours.md", "rh/conges.txt"]

    def test_ids_do_not_depend_on_location(self, tmp_path: Path):
        first = parse_directory(self._docs(tmp_path / "a"))
        second = parse_directory(self._docs(tmp_path / "b"))
        assert [c.doc_id for c in first] == [c.doc_id for c in second]
        assert [c.chunk_id for c in first] == [c.chunk_id for c in second]
