"""Embedding backend – local sentence-transformers (preferred) or OpenAI."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Sequence

import numpy as np

logger = logging.getLogger(__name__)


class BaseEmbedder(ABC):
    """Common interface for all embedding backends."""

    @property
    @abstractmethod
    def dim(self) -> int:
        """Embedding dimensionality."""

    @abstractmethod
    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """
        Encode *texts* into L2-normalised float32 vectors.

        Returns shape (len(texts), self.dim).
        """

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode([text])[0]


# ──────────────────────────────────────────────────────────────────────────────
# Local backend (sentence-transformers)
# ──────────────────────────────────────────────────────────────────────────────

class LocalEmbedder(BaseEmbedder):
    """Embed with a sentence-transformers model (no network needed)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. "
                "Run: pip install sentence-transformers"
            ) from exc

        logger.info("Loading local embedding model: %s", model_name)
        self._model = SentenceTransformer(model_name)
        self._dim: int = self._model.get_sentence_embedding_dimension()
        logger.info("Model loaded – dim=%d", self._dim)

    @property
    def dim(self) -> int:
        return self._dim

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        texts_list = [str(t) for t in texts]
        vecs = self._model.encode(
            texts_list,
            normalize_embeddings=True,
            show_progress_bar=False,
            batch_size=32,
        )
        return np.array(vecs, dtype=np.float32)


# ──────────────────────────────────────────────────────────────────────────────
# OpenAI fallback
# ──────────────────────────────────────────────────────────────────────────────

class OpenAIEmbedder(BaseEmbedder):
    """
    Embed via OpenAI API.

    Requires OPENAI_API_KEY in environment.
    Dimensions: text-embedding-3-small → 1536.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-3-small",
    ) -> None:
        try:
            from openai import OpenAI  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "openai package is not installed. Run: pip install openai"
            ) from exc

        self._client = OpenAI(api_key=api_key)
        self._model = model
        self._dim = 1536  # default for text-embedding-3-small
        logger.info("OpenAI embedder ready – model=%s", model)

    @property
    def dim(self) -> int:
        return self._dim

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        texts_list = [t.replace("\n", " ") for t in texts]
        response = self._client.embeddings.create(
            input=texts_list, model=self._model
        )
        vecs = np.array(
            [item.embedding for item in response.data], dtype=np.float32
        )
        # L2-normalise
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        return vecs / norms


# ──────────────────────────────────────────────────────────────────────────────
# Factory
# ──────────────────────────────────────────────────────────────────────────────

def build_embedder(
    model_name: str = "all-MiniLM-L6-v2",
    openai_api_key: str | None = None,
) -> BaseEmbedder:
    """
    Return the right embedder based on *model_name*.

    If model_name == "openai", use OpenAIEmbedder (requires openai_api_key).
    Otherwise, use LocalEmbedder with the given HuggingFace model name.
    """
    if model_name.lower() == "openai":
        if not openai_api_key:
            raise ValueError(
                "EMBEDDING_MODEL=openai requires OPENAI_API_KEY to be set."
            )
        return OpenAIEmbedder(api_key=openai_api_key)
    return LocalEmbedder(model_name=model_name)
