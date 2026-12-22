"""Keyword (BM25) index factory and public exports.

The keyword index is deliberately in-process and dependency-free. It is a
derived, rebuildable structure: it is populated from the authoritative
PostgreSQL trials, and can be discarded and rebuilt at any time without data
loss. A process-level cache reuses one instance so indexing and retrieval share
the same handle.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.integrations.bm25.base import (
    BM25Document,
    BM25Hit,
    BM25Index,
    BM25IndexError,
)
from app.integrations.bm25.in_memory import InMemoryBM25Index
from app.integrations.bm25.tokenizer import tokenize

__all__ = [
    "BM25Document",
    "BM25Hit",
    "BM25Index",
    "BM25IndexError",
    "InMemoryBM25Index",
    "build_bm25_index",
    "clear_bm25_index_cache",
    "get_bm25_index",
    "tokenize",
]


def build_bm25_index(settings: Settings | None = None) -> BM25Index:
    """Build the keyword index selected by configuration."""
    resolved = settings or get_settings()
    return InMemoryBM25Index(k1=resolved.bm25_k1, b=resolved.bm25_b)


_INDEX_CACHE: dict[tuple[object, ...], BM25Index] = {}


def _index_cache_key(settings: Settings) -> tuple[object, ...]:
    return (settings.bm25_k1, settings.bm25_b)


def get_bm25_index(settings: Settings | None = None) -> BM25Index:
    """Return a process-cached keyword index for the current configuration.

    Caching lets BM25 indexing and retrieval share one in-memory index instead of
    rebuilding it per request. Changing ``BM25_K1``/``BM25_B`` transparently
    builds a fresh index.
    """
    resolved = settings or get_settings()
    key = _index_cache_key(resolved)
    index = _INDEX_CACHE.get(key)
    if index is None:
        index = build_bm25_index(resolved)
        _INDEX_CACHE[key] = index
    return index


def clear_bm25_index_cache() -> None:
    """Clear the cached keyword index (used when configuration changes in tests)."""
    _INDEX_CACHE.clear()
