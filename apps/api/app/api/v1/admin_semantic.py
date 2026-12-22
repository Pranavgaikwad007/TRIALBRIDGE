"""Protected administrative semantic (vector) index endpoints.

Every route on this router is guarded by ``require_admin_access``. Indexing is a
derived operation: it (re)builds the vector index from the authoritative
PostgreSQL trial records and never mutates registry data. A failed indexing run
is recorded and recoverable and does not corrupt ingestion state.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_embedding_model, get_semantic_index_service, get_vector_store
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_admin_access
from app.integrations.vector_store import ChromaVectorStore, VectorStore, VectorStoreError
from app.models.enums import SyncTrigger
from app.repositories.semantic_index_repository import SemanticIndexRepository
from app.schemas.semantic import (
    SemanticIndexRunResponse,
    SemanticIndexStatusResponse,
    SemanticReindexRequest,
)
from app.services.embedding_service import EmbeddingModel, EmbeddingUnavailableError
from app.services.semantic_index_service import SemanticIndexService

router = APIRouter(
    prefix="/admin/semantic",
    tags=["admin"],
    dependencies=[Depends(require_admin_access)],
)


def _vector_store_provider(store: VectorStore) -> str:
    """Best-effort description of the backend actually in use."""
    if isinstance(store, ChromaVectorStore):
        return "chroma"
    return "memory"


@router.post(
    "/reindex",
    response_model=SemanticIndexRunResponse,
    summary="(Re-)index trials into the semantic vector store",
)
def reindex_semantic(
    payload: SemanticReindexRequest,
    db: Session = Depends(get_db),
    service: SemanticIndexService = Depends(get_semantic_index_service),
) -> SemanticIndexRunResponse:
    """Run a full or bounded semantic (re-)indexing pass.

    Unchanged documents are skipped via content hashes, so a routine run only
    embeds trials whose searchable content actually changed. ``rebuild=true``
    wipes stored vectors and re-embeds every document from scratch.
    """
    try:
        run = service.run_index(
            trigger=SyncTrigger.MANUAL,
            rebuild=payload.rebuild,
            prune=payload.prune,
            limit=payload.limit,
        )
    except EmbeddingUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Embedding model unavailable: {exc}",
        ) from exc
    except VectorStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Vector store unavailable: {exc}",
        ) from exc
    return SemanticIndexRunResponse.model_validate(run)


@router.get(
    "/status",
    response_model=SemanticIndexStatusResponse,
    summary="Semantic index status and configuration",
)
def get_semantic_status(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    model: EmbeddingModel = Depends(get_embedding_model),
    store: VectorStore = Depends(get_vector_store),
) -> SemanticIndexStatusResponse:
    """Return semantic index health, embedding configuration, and the latest run."""
    repo = SemanticIndexRepository(db)
    info = model.info
    latest = repo.get_latest_run()
    try:
        indexed_documents = store.count()
        provider = _vector_store_provider(store)
    except VectorStoreError:
        indexed_documents = 0
        provider = settings.vector_store_provider
    return SemanticIndexStatusResponse(
        enabled=settings.semantic_search_enabled,
        vector_store_provider=provider,
        embedding_provider=info.provider,
        embedding_model=info.model_name,
        embedding_model_version=info.model_version,
        embedding_dimension=info.dimension,
        indexed_documents=indexed_documents,
        records_by_status=repo.count_by_status(),
        latest_run=SemanticIndexRunResponse.model_validate(latest) if latest else None,
    )


__all__ = ["get_semantic_status", "reindex_semantic", "router"]
