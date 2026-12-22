"""Dependency-free in-process vector store.

Used for automated tests and as a documented fallback when ChromaDB is
unavailable. It implements the same contract as the Chroma-backed store so
behaviour (deduplication, metadata filtering, scoring) is consistent, but it is
not persistent across process restarts.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from app.integrations.vector_store.base import (
    VectorQueryHit,
    VectorRecord,
    VectorStoreError,
)


def _cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise VectorStoreError(
            f"Embedding dimension mismatch: query has {len(left)}, store has {len(right)}."
        )
    dot = sum(a * b for a, b in zip(left, right, strict=False))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)


def _matches(metadata: dict[str, Any], where: dict[str, Any] | None) -> bool:
    if not where:
        return True
    return all(metadata.get(key) == value for key, value in where.items())


class InMemoryVectorStore:
    """Simple, deterministic vector store backed by Python dictionaries."""

    def __init__(self) -> None:
        self._embeddings: dict[str, list[float]] = {}
        self._metadata: dict[str, dict[str, Any]] = {}
        self._texts: dict[str, str] = {}

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        written = 0
        for record in records:
            self._embeddings[record.id] = list(record.embedding)
            self._metadata[record.id] = dict(record.metadata)
            self._texts[record.id] = record.text
            written += 1
        return written

    def query(
        self,
        embedding: Sequence[float],
        *,
        limit: int,
        where: dict[str, Any] | None = None,
    ) -> list[VectorQueryHit]:
        hits: list[VectorQueryHit] = []
        for document_id, stored in self._embeddings.items():
            metadata = self._metadata.get(document_id, {})
            if not _matches(metadata, where):
                continue
            score = _cosine_similarity(embedding, stored)
            hits.append(
                VectorQueryHit(
                    id=document_id,
                    score=score,
                    metadata=metadata,
                    text=self._texts.get(document_id),
                )
            )
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:limit]

    def get_metadata(self, ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        return {
            document_id: dict(self._metadata[document_id])
            for document_id in ids
            if document_id in self._metadata
        }

    def delete(self, ids: Sequence[str]) -> int:
        removed = 0
        for document_id in ids:
            if document_id in self._embeddings:
                del self._embeddings[document_id]
                self._metadata.pop(document_id, None)
                self._texts.pop(document_id, None)
                removed += 1
        return removed

    def list_ids(self) -> list[str]:
        return list(self._embeddings.keys())

    def count(self) -> int:
        return len(self._embeddings)

    def reset(self) -> None:
        self._embeddings.clear()
        self._metadata.clear()
        self._texts.clear()
