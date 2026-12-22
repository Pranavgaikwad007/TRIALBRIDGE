"""Clinical trial listing, search, and detail endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.enums import RecruitmentStatus
from app.schemas.common import PaginatedResponse
from app.schemas.trial import TrialDetailResponse, TrialSummaryResponse
from app.services.trial_service import TrialService

router = APIRouter(prefix="/trials", tags=["trials"])


@router.get(
    "",
    response_model=PaginatedResponse[TrialSummaryResponse],
    summary="List normalized clinical trials",
)
def list_trials(
    status_filter: RecruitmentStatus | None = Query(
        default=None,
        alias="status",
        description="Filter by official overall recruitment status.",
    ),
    country: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=120),
    condition: str | None = Query(default=None, max_length=200),
    phase: str | None = Query(default=None, max_length=64),
    study_type: str | None = Query(default=None, max_length=64),
    registry_source: str | None = Query(default=None, max_length=50),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TrialSummaryResponse]:
    """Return a paginated list of normalized public clinical trials."""
    service = TrialService(db)
    return service.list_trials(
        status=status_filter.value if status_filter else None,
        country=country,
        city=city,
        condition=condition,
        phase=phase,
        study_type=study_type,
        registry_source=registry_source,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/search",
    response_model=PaginatedResponse[TrialSummaryResponse],
    summary="Search clinical trials by keyword and filters",
)
def search_trials(
    q: str | None = Query(
        default=None,
        max_length=200,
        description="Keyword query matched against ID, title, summary, conditions, and sites.",
    ),
    status_filter: RecruitmentStatus | None = Query(
        default=None,
        alias="status",
        description="Filter by official overall recruitment status.",
    ),
    country: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=120),
    condition: str | None = Query(default=None, max_length=200),
    phase: str | None = Query(default=None, max_length=64),
    study_type: str | None = Query(default=None, max_length=64),
    registry_source: str | None = Query(default=None, max_length=50),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TrialSummaryResponse]:
    """Keyword-based clinical trial search (semantic hybrid retrieval planned for next phase)."""
    service = TrialService(db)
    return service.list_trials(
        query=q,
        status=status_filter.value if status_filter else None,
        country=country,
        city=city,
        condition=condition,
        phase=phase,
        study_type=study_type,
        registry_source=registry_source,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{registry_id}",
    response_model=TrialDetailResponse,
    summary="Get full clinical trial details by registry identifier",
)
def get_trial_by_registry_id(
    registry_id: str,
    registry_source: str | None = Query(default=None, max_length=50),
    db: Session = Depends(get_db),
) -> TrialDetailResponse:
    """Return full normalized trial metadata, eligibility criteria, sites, and status history."""
    service = TrialService(db)
    trial = service.get_trial(registry_id, registry_source=registry_source)
    if trial is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trial '{registry_id}' not found.",
        )
    return trial
