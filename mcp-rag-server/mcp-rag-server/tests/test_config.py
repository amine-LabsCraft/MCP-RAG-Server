"""Unit tests for rag.config (paths)."""

from __future__ import annotations

from pathlib import Path

import pytest

from rag.config import Settings

PROJECT = Path(__file__).resolve().parent.parent
VARIABLES = ("DB_PATH", "DOCS_DIR", "INDEX_DIR")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ignore the developer's own .env and run from an unrelated folder."""
    for name in VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def test_defaults_point_to_project_folder():
    s = Settings.from_env()
    assert s.db_path == PROJECT / "data" / "app.db"
    assert s.docs_dir == PROJECT / "docs"
    assert s.index_dir == PROJECT / "data" / "index"


def test_relative_path_starts_at_project_folder(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DOCS_DIR", "mes_documents")
    assert Settings.from_env().docs_dir == PROJECT / "mes_documents"


def test_absolute_path_is_kept(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "autre.db"))
    assert Settings.from_env().db_path == tmp_path / "autre.db"
