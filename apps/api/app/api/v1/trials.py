"""Clinical trial listing, search, and detail endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_eligibility_criteria_service, get_site_service
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_admin_access
from app.models.enums import RecruitmentStatus
from app.schemas.common import PaginatedResponse
from app.schemas.eligibility import (
    EligibilityExtractionRequest,
    TrialEligibilityCriteriaResponse,
)
from app.schemas.site import ResearchSiteResponse
from app.schemas.trial import TrialDetailResponse, TrialSummaryResponse
from app.services.eligibility_criteria_service import EligibilityCriteriaService
from app.services.site_service import SiteService
from app.services.trial_service import TrialService

router = APIRouter(prefix="/trials", tags=["trials"])


@router.get(
    "",
    response_model=PaginatedResponse[TrialSummaryResponse],
    summary="List normalized clinical trials",
)
def list_trials(
    q: str | None = Query(
        default=None,
        max_length=200,
        description="Optional keyword query matched against ID, title, summary, conditions, and sites.",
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
    """Return a paginated list of normalized public clinical trials."""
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


@router.get(
    "/{registry_id}/sites",
    response_model=list[ResearchSiteResponse],
    summary="List research centres (sites) for a trial",
)
def get_trial_sites(
    registry_id: str,
    service: SiteService = Depends(get_site_service),
) -> list[ResearchSiteResponse]:
    """Return every research centre registered for a trial.

    Each site carries its own verification status and address. A site being
    listed does not confirm that the centre is enrolling or has an open place.
    """
    sites = service.sites_for_trial(registry_id)
    if sites is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trial '{registry_id}' not found.",
        )
    return sites


@router.get(
    "/{registry_id}/eligibility-criteria",
    response_model=TrialEligibilityCriteriaResponse,
    summary="Get structured eligibility criteria for a trial",
)
def get_trial_eligibility_criteria(
    registry_id: str,
    registry_source: str | None = Query(default=None, max_length=50),
    use_llm: bool = Query(
        default=False,
        description=(
            "Allow the optional LLM-assisted interpreter for complex criteria when "
            "configured. Disabled by default."
        ),
    ),
    service: EligibilityCriteriaService = Depends(get_eligibility_criteria_service),
) -> TrialEligibilityCriteriaResponse:
    """Return a trial's structured eligibility criteria, extracting them on demand.

    The original registry text is always preserved on every criterion. Criteria
    that cannot be interpreted with confidence are kept with ``requires_review``
    and evaluate to UNKNOWN rather than being force-fit into a wrong structure.
    """
    if use_llm:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "LLM-assisted extraction requires administrative access via "
                "POST /api/v1/trials/{registry_id}/eligibility-criteria/extract."
            ),
        )
    response = service.criteria_for_registry_id(
        registry_id, registry_source=registry_source, use_llm=False
    )
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trial '{registry_id}' not found.",
        )
    return response


@router.post(
    "/{registry_id}/eligibility-criteria/extract",
    response_model=TrialEligibilityCriteriaResponse,
    summary="(Re-)extract structured eligibility criteria for a trial",
    dependencies=[Depends(require_admin_access)],
)
def extract_trial_eligibility_criteria(
    registry_id: str,
    payload: EligibilityExtractionRequest | None = None,
    registry_source: str | None = Query(default=None, max_length=50),
    settings: Settings = Depends(get_settings),
    service: EligibilityCriteriaService = Depends(get_eligibility_criteria_service),
) -> TrialEligibilityCriteriaResponse:
    """(Re-)extract and persist a trial's structured criteria.

    This is an administrative operation (it may invoke the optional LLM
    interpreter and rewrites the stored criteria), so it is protected by the
    administrative key. Re-extraction replaces the stored criteria for the trial;
    the original registry text is preserved on every row.
    """
    if not settings.eligibility_extraction_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Eligibility-criteria extraction is disabled by configuration.",
        )
    body = payload or EligibilityExtractionRequest()
    response = service.extract_for_registry_id(
        registry_id,
        registry_source=registry_source,
        use_llm=body.use_llm,
        limit=body.limit,
    )
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trial '{registry_id}' not found.",
        )
    return response
