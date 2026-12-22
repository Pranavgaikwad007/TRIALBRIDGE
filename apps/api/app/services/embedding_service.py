"""Configurable embedding engine for semantic clinical trial retrieval.

The engine is intentionally provider-agnostic so the underlying embedding model
can be swapped (for example a biomedical or multilingual model) without touching
retrieval or indexing code:

- ``sentence_transformers``: the real semantic model (default
  ``sentence-transformers/all-MiniLM-L6-v2``, a lightweight baseline).
- ``deterministic``: a dependency-free feature-hashing embedder used for offline
  development and automated tests. It is deterministic but is **not** a semantic
  model and must never be presented as medically meaningful.

Importantly, the baseline model is **not medically validated**. Semantic
similarity produced here is a discovery signal only and never a clinical
eligibility or success-probability judgement.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+")

DETERMINISTIC_PROVIDER = "deterministic"
SENTENCE_TRANSFORMERS_PROVIDER = "sentence_transformers"

DETERMINISTIC_MODEL_NAME = "trialbridge-deterministic-feature-hash"


class EmbeddingUnavailableError(RuntimeError):
    """Raised when the configured embedding provider cannot be initialised."""


@dataclass(frozen=True)
class EmbeddingModelInfo:
    """Serialisable identity and shape of a loaded embedding model."""

    provider: str
    model_name: str
    model_version: str | None
    dimension: int
    normalize: bool


@runtime_checkable
class EmbeddingModel(Protocol):
    """Minimal embedding contract consumed by indexing and retrieval services."""

    @property
    def info(self) -> EmbeddingModelInfo: ...

    @property
    def dimension(self) -> int: ...

    def encode(self, texts: Sequence[str]) -> list[list[float]]: ...


def _l2_normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


class DeterministicEmbeddingModel:
    """Dependency-free feature-hashing embedder.

    Deterministic and offline by design so CI never downloads a model. It hashes
    unigrams and bigrams into a fixed-dimension vector, which yields usable
    lexical overlap for tests but is explicitly **not** a semantic model.
    """

    def __init__(self, *, dimension: int = 256, normalize: bool = True) -> None:
        if dimension < 8:
            raise ValueError("dimension must be at least 8")
        self._dimension = dimension
        self._normalize = normalize

    @property
    def info(self) -> EmbeddingModelInfo:
        return EmbeddingModelInfo(
            provider=DETERMINISTIC_PROVIDER,
            model_name=DETERMINISTIC_MODEL_NAME,
            model_version="1",
            dimension=self._dimension,
            normalize=self._normalize,
        )

    @property
    def dimension(self) -> int:
        return self._dimension

    def _encode_one(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        tokens = _TOKEN_RE.findall((text or "").lower())
        features = list(tokens)
        bigrams = zip(tokens, tokens[1:], strict=False)
        features.extend(f"{first} {second}" for first, second in bigrams)
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            vector[int.from_bytes(digest, "big") % self._dimension] += 1.0
        return _l2_normalize(vector) if self._normalize else vector

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._encode_one(text) for text in texts]


class SentenceTransformerEmbeddingModel:
    """Sentence Transformers backed embedder (real semantic model)."""

    def __init__(
        self,
        model_name: str,
        *,
        model_version: str | None = None,
        device: str = "cpu",
        batch_size: int = 32,
        normalize: bool = True,
        cache_dir: str | None = None,
        trust_remote_code: bool = False,
    ) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except Exception as exc:  # pragma: no cover - depends on optional dependency
            raise EmbeddingUnavailableError(
                "The 'sentence-transformers' package is not installed or failed to import."
            ) from exc

        try:
            self._model = SentenceTransformer(
                model_name,
                device=device,
                cache_folder=cache_dir,
                trust_remote_code=trust_remote_code,
            )
        except Exception as exc:
            raise EmbeddingUnavailableError(
                f"Failed to load embedding model '{model_name}': {exc}"
            ) from exc

        dimension = int(self._model.get_sentence_embedding_dimension() or 0)
        if dimension <= 0:
            raise EmbeddingUnavailableError(
                f"Embedding model '{model_name}' reported an invalid embedding dimension."
            )
        self._batch_size = batch_size
        self._normalize = normalize
        self._info = EmbeddingModelInfo(
            provider=SENTENCE_TRANSFORMERS_PROVIDER,
            model_name=model_name,
            model_version=model_version,
            dimension=dimension,
            normalize=normalize,
        )

    @property
    def info(self) -> EmbeddingModelInfo:
        return self._info

    @property
    def dimension(self) -> int:
        return self._info.dimension

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        embeddings = self._model.encode(
            list(texts),
            batch_size=self._batch_size,
            normalize_embeddings=self._normalize,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [[float(value) for value in vector] for vector in embeddings]


def build_embedding_model(settings: Settings | None = None) -> EmbeddingModel:
    """Build the embedding model selected by configuration.

    With ``EMBEDDING_PROVIDER=auto`` (default) the real Sentence Transformers
    model is attempted first and the deterministic embedder is used as a
    documented fallback when the dependency or model weights are unavailable.
    Choosing an explicit provider that cannot be loaded raises
    :class:`EmbeddingUnavailableError`.
    """
    resolved = settings or get_settings()
    provider = resolved.embedding_provider

    if provider == DETERMINISTIC_PROVIDER:
        return DeterministicEmbeddingModel(
            dimension=resolved.deterministic_embedding_dimension,
            normalize=resolved.embedding_normalize,
        )

    try:
        return SentenceTransformerEmbeddingModel(
            resolved.embedding_model_name,
            model_version=resolved.embedding_model_version,
            device=resolved.embedding_device,
            batch_size=resolved.embedding_batch_size,
            normalize=resolved.embedding_normalize,
            cache_dir=resolved.embedding_cache_dir,
            trust_remote_code=resolved.embedding_trust_remote_code,
        )
    except EmbeddingUnavailableError:
        if provider == SENTENCE_TRANSFORMERS_PROVIDER:
            raise
        logger.warning(
            "Sentence Transformers unavailable (model=%s); falling back to the "
            "deterministic embedder. Semantic quality will be degraded.",
            resolved.embedding_model_name,
        )
        return DeterministicEmbeddingModel(
            dimension=resolved.deterministic_embedding_dimension,
            normalize=resolved.embedding_normalize,
        )


_MODEL_CACHE: dict[tuple[object, ...], EmbeddingModel] = {}


def _model_cache_key(settings: Settings) -> tuple[object, ...]:
    return (
        settings.embedding_provider,
        settings.embedding_model_name,
        settings.embedding_model_version,
        settings.embedding_device,
        settings.embedding_batch_size,
        settings.embedding_normalize,
        settings.embedding_cache_dir,
        settings.embedding_trust_remote_code,
        settings.deterministic_embedding_dimension,
    )


def get_embedding_model(settings: Settings | None = None) -> EmbeddingModel:
    """Return a process-cached embedding model for the current configuration.

    Caching prevents reloading (or re-downloading) the underlying model on every
    request. The cache is keyed by the relevant configuration, so changing any
    embedding setting transparently builds a fresh model.
    """
    resolved = settings or get_settings()
    key = _model_cache_key(resolved)
    model = _MODEL_CACHE.get(key)
    if model is None:
        model = build_embedding_model(resolved)
        _MODEL_CACHE[key] = model
    return model


def clear_embedding_model_cache() -> None:
    """Clear the cached embedding model (used when configuration changes in tests)."""
    _MODEL_CACHE.clear()


__all__ = [
    "DETERMINISTIC_PROVIDER",
    "SENTENCE_TRANSFORMERS_PROVIDER",
    "DeterministicEmbeddingModel",
    "EmbeddingModel",
    "EmbeddingModelInfo",
    "EmbeddingUnavailableError",
    "SentenceTransformerEmbeddingModel",
    "build_embedding_model",
    "clear_embedding_model_cache",
    "get_embedding_model",
]
