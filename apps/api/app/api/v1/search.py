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
from app.services.multilingual_query import understand_query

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
    language: str | None = Query(default=None, max_length=12),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=200,
        description="Maximum number of trials to return (clamped to the server maximum).",
    ),
    country: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=120),
    latitude: float | None = Query(
        default=None, ge=-90, le=90, description="Optional user-supplied latitude (WGS84)."
    ),
    longitude: float | None = Query(
        default=None, ge=-180, le=180, description="Optional user-supplied longitude (WGS84)."
    ),
    radius_km: float | None = Query(
        default=None,
        gt=0,
        description=(
            "Restrict results to trials with a site within this many kilometres of "
            "the supplied coordinates. Requires latitude and longitude."
        ),
    ),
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

    Optional geographic filters (``country``/``state``/``city`` and the explicit
    ``latitude``/``longitude``/``radius_km`` proximity constraint) restrict results
    to trials that genuinely have a matching site. Distance is a configurable
    ranking signal (weight 0 by default) and never overrides clinical relevance.
    """
    filters = HybridSearchFilters(
        recruitment_status=recruitment_status.value if recruitment_status else None,
        country=country,
        city=city,
        state=state,
        study_phase=phase,
        condition=condition,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km if (latitude is not None and longitude is not None) else None,
    )
    understanding = understand_query(q, language)
    try:
        outcome = service.search(understanding.retrieval_query, limit=limit, filters=filters)
    except HybridSearchConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    response = build_hybrid_search_response(outcome, trial_service=TrialService(db, settings))
    response.query = q
    response.query_understanding = understanding
    return response
