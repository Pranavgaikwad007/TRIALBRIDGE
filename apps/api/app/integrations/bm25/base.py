"""Registry-agnostic keyword (BM25) index contract for hybrid retrieval.

Like the vector store, the BM25 index is a **derived, rebuildable index**:
PostgreSQL remains the authoritative source of truth. Implementations must be
safe to rebuild from scratch at any time, and every hit is keyed by a stable
document id (``"{trial_id}::{variant}"``) so duplicates are impossible and hits
can always be resolved back to the authoritative trial record.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


class BM25IndexError(RuntimeError):
    """Raised when the keyword index cannot fulfil a request."""


@dataclass(frozen=True)
class BM25Document:
    """A single indexable keyword document."""

    id: str
    trial_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BM25Hit:
    """A keyword retrieval hit with a raw, unbounded Okapi BM25 score."""

    id: str
    trial_id: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class BM25Index(Protocol):
    """Minimal contract implemented by the keyword index backend."""

    def index(self, documents: Sequence[BM25Document]) -> int:
        """Insert or replace documents by id. Returns the number written."""
        ...

    def query(
        self,
        text: str,
        *,
        limit: int,
        where: dict[str, Any] | None = None,
    ) -> list[BM25Hit]:
        """Return the highest-scoring documents, optionally filtered by metadata."""
        ...

    def delete(self, ids: Sequence[str]) -> int:
        """Delete documents by id. Returns the number removed."""
        ...

    def list_ids(self) -> list[str]:
        """Return every indexed document id (used for reconciliation)."""
        ...

    def count(self) -> int:
        """Return the number of indexed documents."""
        ...

    def reset(self) -> None:
        """Remove every indexed document (used by full rebuilds)."""
        ...
