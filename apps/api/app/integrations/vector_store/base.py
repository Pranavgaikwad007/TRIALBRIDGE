"""Registry-agnostic vector store contract used for semantic retrieval.

The vector store is a **derived, rebuildable index**: PostgreSQL remains the
authoritative source of truth. Implementations must therefore be safe to rebuild
from scratch at any time, and callers must always resolve hits back to the
database before returning them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


class VectorStoreError(RuntimeError):
    """Raised when the vector store backend cannot fulfil a request."""


@dataclass(frozen=True)
class VectorRecord:
    """A single embedded document to store."""

    id: str
    embedding: list[float]
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class VectorQueryHit:
    """A retrieval hit with a cosine similarity score in ``[-1.0, 1.0]``."""

    id: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)
    text: str | None = None


@runtime_checkable
class VectorStore(Protocol):
    """Minimal contract implemented by every vector store backend."""

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        """Insert or replace records by id. Returns the number written."""
        ...

    def query(
        self,
        embedding: Sequence[float],
        *,
        limit: int,
        where: dict[str, Any] | None = None,
    ) -> list[VectorQueryHit]:
        """Return the most similar records, optionally filtered by scalar metadata."""
        ...

    def get_metadata(self, ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        """Return stored metadata keyed by document id (missing ids are omitted)."""
        ...

    def delete(self, ids: Sequence[str]) -> int:
        """Delete records by id. Returns the number removed."""
        ...

    def list_ids(self) -> list[str]:
        """Return every stored document id (used for stale-vector reconciliation)."""
        ...

    def count(self) -> int:
        """Return the number of stored vectors."""
        ...

    def reset(self) -> None:
        """Remove every stored vector (used by full rebuilds)."""
        ...
