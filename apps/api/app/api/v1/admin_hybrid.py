"""Protected administrative hybrid-search diagnostics endpoints.

Every route on this router is guarded by ``require_admin_access``. Hybrid search
fuses a keyword (BM25) and a semantic (vector) result list with Reciprocal Rank
Fusion; the routes here expose the *internal* view of that process:

- index health and the effective ranking configuration,
- a per-request retrieval breakdown (component counts, duplicates removed,
  latency, failed components) alongside the fused results, and
- a keyword (BM25) index rebuild.

All of this is derived, rebuildable data. Rebuilding the keyword index never
mutates the authoritative PostgreSQL registry records. Ranking information
describes *retrieval relevance* only and is never a clinical judgement.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_bm25_index,
    get_bm25_index_service,
    get_hybrid_search_service,
    get_vector_store,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_admin_access
from app.integrations.bm25 import BM25Index
from app.integrations.vector_store import VectorStore, VectorStoreError
from app.models.enums import RecruitmentStatus
from app.schemas.hybrid import (
    HybridIndexStatusResponse,
    HybridReindexRequest,
    HybridReindexResponse,
    HybridSearchAdminResponse,
)
from app.services.bm25_index_service import BM25IndexService
from app.services.hybrid_search_service import (
    HybridSearchConfigError,
    HybridSearchFilters,
    HybridSearchService,
    build_hybrid_search_response,
)
from app.services.trial_service import TrialService

router = APIRouter(
    prefix="/admin/hybrid",
    tags=["admin"],
    dependencies=[Depends(require_admin_access)],
)


@router.get(
    "/status",
    response_model=HybridIndexStatusResponse,
    summary="Hybrid retrieval index status and ranking configuration",
)
def get_hybrid_status(
    settings: Settings = Depends(get_settings),
    index: BM25Index = Depends(get_bm25_index),
    store: VectorStore = Depends(get_vector_store),
    service: HybridSearchService = Depends(get_hybrid_search_service),
) -> HybridIndexStatusResponse:
    """Return keyword index size, semantic index size, and the effective ranking config."""
    try:
        bm25_documents = index.count()
    except Exception:  # pragma: no cover - index count must not break the status route
        bm25_documents = 0
    try:
        semantic_documents = store.count()
    except VectorStoreError:
        semantic_documents = 0
    return HybridIndexStatusResponse(
        enabled=settings.hybrid_search_enabled,
        bm25_enabled=settings.bm25_enabled,
        bm25_documents=bm25_documents,
        semantic_enabled=settings.semantic_search_enabled,
        semantic_documents=semantic_documents,
        ranking_config=service.ranking_config(),
    )


@router.get(
    "/diagnostics",
    response_model=HybridSearchAdminResponse,
    summary="Run a hybrid search and return results plus retrieval diagnostics",
)
def hybrid_diagnostics(
    q: str = Query(
        ...,
        min_length=1,
        max_length=500,
        description="Query to diagnose across the keyword and semantic retrievers.",
    ),
    limit: int | None = Query(default=None, ge=1, le=200),
    country: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=120),
    phase: str | None = Query(default=None, max_length=64),
    recruitment_status: RecruitmentStatus | None = Query(default=None),
    condition: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: HybridSearchService = Depends(get_hybrid_search_service),
) -> HybridSearchAdminResponse:
    """Execute a hybrid search and expose component counts, latency and configuration.

    A failure in one retrieval component does not make the search unavailable: the
    response is returned ``partial`` with the failing component reported in
    ``diagnostics.failed_components``.
    """
    filters = HybridSearchFilters(
        recruitment_status=recruitment_status.value if recruitment_status else None,
        country=country,
        city=city,
        study_phase=phase,
        condition=condition,
    )
    try:
        outcome = service.search(q, limit=limit, filters=filters)
    except HybridSearchConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return HybridSearchAdminResponse(
        results=build_hybrid_search_response(outcome, trial_service=TrialService(db, settings)),
        diagnostics=outcome.diagnostics,
    )


@router.post(
    "/reindex",
    response_model=HybridReindexResponse,
    summary="(Re-)build the keyword (BM25) index from PostgreSQL trials",
)
def reindex_hybrid(
    payload: HybridReindexRequest,
    service: BM25IndexService = Depends(get_bm25_index_service),
) -> HybridReindexResponse:
    """Rebuild the keyword index from the authoritative PostgreSQL trial records.

    The keyword index is a derived, rebuildable structure: rebuilding it never
    mutates registry data. Document ids are stable (``"{trial_id}::{variant}"``),
    so re-indexing is idempotent and cannot leave duplicate or obsolete keyword
    documents behind.
    """
    stats = service.rebuild(limit=payload.limit)
    return HybridReindexResponse(
        trials_indexed=stats.trials_indexed,
        documents_indexed=stats.documents_indexed,
    )


__all__ = ["get_hybrid_status", "hybrid_diagnostics", "reindex_hybrid", "router"]
