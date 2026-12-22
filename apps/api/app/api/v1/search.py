"""Semantic (natural-language) and hybrid clinical trial retrieval endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_hybrid_search_service, get_semantic_search_service
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.enums import RecruitmentStatus
from app.schemas.hybrid import HybridSearchResponse
from app.schemas.semantic import SemanticSearchResponse
from app.services.hybrid_search_service import (
    HybridSearchConfigError,
    HybridSearchFilters,
    HybridSearchService,
    build_hybrid_search_response,
)
from app.services.semantic_search_service import (
    SemanticSearchConfigError,
    SemanticSearchFilters,
    SemanticSearchService,
    build_semantic_search_response,
)
from app.services.trial_service import TrialService

router = APIRouter(prefix="/search", tags=["search"])


@router.get(
    "/semantic",
    response_model=SemanticSearchResponse,
    summary="Semantic (natural-language) clinical trial retrieval",
)
def semantic_search(
    q: str = Query(
        ...,
        min_length=1,
        max_length=500,
        description="Natural-language description of the trial being sought.",
    ),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=200,
        description="Maximum number of trials to return (clamped to the server maximum).",
    ),
    status_filter: RecruitmentStatus | None = Query(
        default=None,
        alias="status",
        description="Filter by official overall recruitment status.",
    ),
    country: str | None = Query(default=None, max_length=120),
    phase: str | None = Query(default=None, max_length=64, description="Study phase filter."),
    condition: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: SemanticSearchService = Depends(get_semantic_search_service),
) -> SemanticSearchResponse:
    """Retrieve trials semantically similar to a natural-language query.

    Results are resolved against the authoritative PostgreSQL records and include
    similarity scores, which are a discovery signal only — never a clinical
    eligibility decision or a probability of enrolment success.
    """
    filters = SemanticSearchFilters(
        recruitment_status=status_filter.value if status_filter else None,
        country=country,
        study_phase=phase,
        condition=condition,
    )
    effective_limit = limit or settings.semantic_search_default_limit
    effective_limit = max(1, min(effective_limit, settings.semantic_search_max_limit))
    try:
        hits = service.search(q, limit=effective_limit, filters=filters)
    except SemanticSearchConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return build_semantic_search_response(
        hits,
        query=q,
        limit=effective_limit,
        filters=filters,
        trial_service=TrialService(db, settings),
    )


@router.get(
    "/hybrid",
    response_model=HybridSearchResponse,
    summary="Hybrid (keyword + semantic) clinical trial retrieval",
)
def hybrid_search(
    q: str = Query(
        ...,
        min_length=1,
        max_length=500,
        description="Natural-language description of the trial being sought.",
    ),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=200,
        description="Maximum number of trials to return (clamped to the server maximum).",
    ),
    country: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=120),
    phase: str | None = Query(default=None, max_length=64, description="Study phase filter."),
    recruitment_status: RecruitmentStatus | None = Query(
        default=None,
        description="Filter by official overall recruitment status (registry record only).",
    ),
    condition: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: HybridSearchService = Depends(get_hybrid_search_service),
) -> HybridSearchResponse:
    """Retrieve trials by fusing BM25 keyword and semantic vector retrieval.

    Results are fused with Reciprocal Rank Fusion and refined by optional ranking
    signals. Ranks and scores describe *retrieval relevance* only — never clinical
    eligibility, medical suitability, diagnosis, or treatment. A registry
    recruitment status never confirms hospital-level site availability, and if one
    retrieval component fails the response is returned ``partial`` rather than
    failing entirely.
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
    return build_hybrid_search_response(outcome, trial_service=TrialService(db, settings))
