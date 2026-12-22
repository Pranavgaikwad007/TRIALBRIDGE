"""ChromaDB-backed persistent vector store.

ChromaDB is an optional dependency: importing this module never imports
``chromadb`` at module import time. The client is created lazily in
:meth:`ChromaVectorStore._client_or_raise` so the application still starts (with
a documented in-process fallback) when ChromaDB is unavailable.

The store is treated as a rebuildable derived index — PostgreSQL remains the
authoritative source of truth for every trial record.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.integrations.vector_store.base import (
    VectorQueryHit,
    VectorRecord,
    VectorStoreError,
)

logger = logging.getLogger(__name__)


class ChromaVectorStore:
    """Persistent vector store using a local ChromaDB collection (cosine space)."""

    def __init__(
        self,
        *,
        persist_directory: str,
        collection_name: str,
    ) -> None:
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self._client: Any = None
        self._collection: Any = None

    def _client_or_raise(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            import chromadb
        except Exception as exc:  # pragma: no cover - depends on optional dependency
            raise VectorStoreError(
                "The 'chromadb' package is not installed or failed to import."
            ) from exc
        try:
            Path(self.persist_directory).mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=self.persist_directory)
        except Exception as exc:
            raise VectorStoreError(f"Failed to initialize ChromaDB client: {exc}") from exc
        return self._client

    def _collection_or_raise(self) -> Any:
        if self._collection is not None:
            return self._collection
        client = self._client_or_raise()
        try:
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:
            raise VectorStoreError(
                f"Failed to open ChromaDB collection '{self.collection_name}': {exc}"
            ) from exc
        return self._collection

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        if not records:
            return 0
        collection = self._collection_or_raise()
        try:
            collection.upsert(
                ids=[record.id for record in records],
                embeddings=[list(record.embedding) for record in records],
                documents=[record.text for record in records],
                metadatas=[dict(record.metadata) for record in records],
            )
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB upsert failed: {exc}") from exc
        return len(records)

    def query(
        self,
        embedding: Sequence[float],
        *,
        limit: int,
        where: dict[str, Any] | None = None,
    ) -> list[VectorQueryHit]:
        collection = self._collection_or_raise()
        try:
            result = collection.query(
                query_embeddings=[list(embedding)],
                n_results=limit,
                where=where or None,
                include=["metadatas", "documents", "distances"],
            )
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB query failed: {exc}") from exc

        ids = (result.get("ids") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        hits: list[VectorQueryHit] = []
        for index, document_id in enumerate(ids):
            distance = distances[index] if index < len(distances) else 1.0
            metadata = metadatas[index] if index < len(metadatas) else {}
            text = documents[index] if index < len(documents) else None
            # Chroma cosine space reports distance = 1 - cosine_similarity.
            hits.append(
                VectorQueryHit(
                    id=document_id,
                    score=1.0 - float(distance),
                    metadata=dict(metadata or {}),
                    text=text,
                )
            )
        return hits

    def get_metadata(self, ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        if not ids:
            return {}
        collection = self._collection_or_raise()
        result = collection.get(ids=list(ids), include=["metadatas"])
        found_ids = result.get("ids") or []
        metadatas = result.get("metadatas") or []
        return {
            document_id: dict(metadatas[index] or {})
            for index, document_id in enumerate(found_ids)
            if index < len(metadatas)
        }

    def delete(self, ids: Sequence[str]) -> int:
        if not ids:
            return 0
        collection = self._collection_or_raise()
        try:
            collection.delete(ids=list(ids))
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB delete failed: {exc}") from exc
        return len(ids)

    def list_ids(self) -> list[str]:
        collection = self._collection_or_raise()
        result = collection.get(include=[])
        return list(result.get("ids") or [])

    def count(self) -> int:
        return int(self._collection_or_raise().count())

    def reset(self) -> None:
        client = self._client_or_raise()
        try:
            client.delete_collection(name=self.collection_name)
        except Exception:  # pragma: no cover - collection may not exist yet
            logger.debug("ChromaDB collection '%s' absent during reset.", self.collection_name)
        self._collection = None
