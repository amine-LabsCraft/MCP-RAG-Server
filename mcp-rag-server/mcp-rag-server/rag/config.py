"""Centralised configuration loaded from .env / environment variables."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

# Load .env from project root (two levels up from this file)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env", override=True)


class Settings(BaseModel):
    """All tuneable knobs in one place."""

    # Paths
    db_path: Path = Field(default=_PROJECT_ROOT / "data/app.db")
    docs_dir: Path = Field(default=_PROJECT_ROOT / "docs")
    index_dir: Path = Field(default=_PROJECT_ROOT / "data/index")

    # Embedding
    embedding_model: str = Field(default="all-MiniLM-L6-v2")
    openai_api_key: str | None = Field(default=None)
    openai_embedding_model: str = Field(default="text-embedding-3-small")

    # Chunking
    chunk_size: int = Field(default=1000, ge=200, le=4000)
    chunk_overlap: int = Field(default=150, ge=0, le=500)

    # Logging
    log_level: str = Field(default="INFO")

    @field_validator("db_path", "docs_dir", "index_dir", mode="before")
    @classmethod
    def _to_path(cls, v: str | Path) -> Path:
        # Relative paths start at the project folder, not at the current one:
        # Claude Desktop launches the server from its own directory.
        return _PROJECT_ROOT / v

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_path=Path(os.getenv("DB_PATH", str(_PROJECT_ROOT / "data/app.db"))),
            docs_dir=Path(os.getenv("DOCS_DIR", str(_PROJECT_ROOT / "docs"))),
            index_dir=Path(os.getenv("INDEX_DIR", str(_PROJECT_ROOT / "data/index"))),
            embedding_model=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_embedding_model=os.getenv(
                "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
            ),
            chunk_size=int(os.getenv("CHUNK_SIZE", "1000")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "150")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


# Singleton
settings = Settings.from_env()


def configure_logging() -> None:
    """Set up root logger once."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
        datefmt="%H:%M:%S",
    )