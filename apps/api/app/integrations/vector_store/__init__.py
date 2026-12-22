"""Vector store factory and public exports."""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings
from app.integrations.vector_store.base import (
    VectorQueryHit,
    VectorRecord,
    VectorStore,
    VectorStoreError,
)
from app.integrations.vector_store.chroma import ChromaVectorStore
from app.integrations.vector_store.in_memory import InMemoryVectorStore

logger = logging.getLogger(__name__)

__all__ = [
    "ChromaVectorStore",
    "InMemoryVectorStore",
    "VectorQueryHit",
    "VectorRecord",
    "VectorStore",
    "VectorStoreError",
    "build_vector_store",
    "clear_vector_store_cache",
    "get_vector_store",
]


def build_vector_store(settings: Settings | None = None) -> VectorStore:
    """Build the configured vector store.

    ``VECTOR_STORE_PROVIDER=auto`` (default) prefers persistent ChromaDB storage
    and falls back to the in-process store when ChromaDB is unavailable, so the
    registry database continues to function without semantic retrieval.
    """
    resolved = settings or get_settings()
    provider = resolved.vector_store_provider

    if provider == "memory":
        return InMemoryVectorStore()

    try:
        store = ChromaVectorStore(
            persist_directory=resolved.chroma_persist_directory,
            collection_name=resolved.chroma_collection_name,
        )
        # Force lazy client/collection creation so an unavailable dependency is
        # detected here rather than on the first user-facing request.
        store.count()
        return store
    except VectorStoreError:
        if provider == "chroma":
            raise
        logger.warning(
            "ChromaDB unavailable; falling back to the in-process vector store. "
            "Semantic vectors will not persist across restarts."
        )
        return InMemoryVectorStore()


_STORE_CACHE: dict[tuple[object, ...], VectorStore] = {}


def _store_cache_key(settings: Settings) -> tuple[object, ...]:
    return (
        settings.vector_store_provider,
        settings.chroma_persist_directory,
        settings.chroma_collection_name,
    )


def get_vector_store(settings: Settings | None = None) -> VectorStore:
    """Return a process-cached vector store for the current configuration.

    A single instance is reused so indexing and retrieval share the same
    collection handle and do not reopen persistent storage on every request.
    """
    resolved = settings or get_settings()
    key = _store_cache_key(resolved)
    store = _STORE_CACHE.get(key)
    if store is None:
        store = build_vector_store(resolved)
        _STORE_CACHE[key] = store
    return store


def clear_vector_store_cache() -> None:
    """Clear the cached vector store (used when configuration changes in tests)."""
    _STORE_CACHE.clear()
