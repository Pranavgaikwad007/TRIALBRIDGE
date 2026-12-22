"""Research-centre (site) discovery endpoints.

These endpoints complement — and do not replace — trial search and patient
matching. Distances are always returned in kilometres. Coordinates supplied by
the caller are used only for the duration of the request: they are never stored
as a substitute for an explicit, user-chosen location, and the server's own
(IP-derived) location is never used in their place.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_site_service
from app.core.config import Settings, get_settings
from app.core.security import require_admin_access
from app.models.enums import RecruitmentStatus, SiteVerificationStatus
from app.repositories.site_repository import SiteFilters
from app.schemas.common import PaginatedResponse
from app.schemas.site import (
    SITE_VERIFICATION_STATE_MEANINGS,
    NearbySitesResponse,
    ResearchSiteResponse,
    SiteTrialsResponse,
    SiteVerificationStateInfo,
    SiteVerificationUpdateRequest,
)
from app.services.geo import clamp_radius_km, is_valid_coordinates
from app.services.site_service import SiteService

router = APIRouter(prefix="/sites", tags=["sites"])


def _build_filters(
    *,
    city: str | None,
    state_: str | None,
    country: str | None,
    postal_code: str | None,
    registry_source: str | None,
    recruitment_status: RecruitmentStatus | None,
    phase: str | None,
    verification_status: SiteVerificationStatus | None,
    has_coordinates: bool | None,
) -> SiteFilters:
    return SiteFilters(
        city=city,
        state=state_,
        country=country,
        postal_code=postal_code,
        registry_source=registry_source,
        recruitment_status=recruitment_status.value if recruitment_status else None,
        study_phase=phase,
        verification_status=verification_status.value if verification_status else None,
        has_coordinates=has_coordinates,
    )


@router.get(
    "",
    response_model=PaginatedResponse[ResearchSiteResponse],
    summary="List research centres (clinical trial sites)",
)
def list_sites(
    city: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=120),
    country: str | None = Query(default=None, max_length=120),
    postal_code: str | None = Query(default=None, max_length=32),
    registry_source: str | None = Query(default=None, max_length=50),
    recruitment_status: RecruitmentStatus | None = Query(
        default=None,
        alias="status",
        description="Filter by the associated trial's official recruitment status.",
    ),
    phase: str | None = Query(default=None, max_length=64),
    verification_status: SiteVerificationStatus | None = Query(default=None),
    has_coordinates: bool | None = Query(
        default=None, description="Restrict to sites with (or without) usable coordinates."
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    service: SiteService = Depends(get_site_service),
) -> PaginatedResponse[ResearchSiteResponse]:
    """List research centres across all trials with composable filters.

    A research centre is a *site of a trial*. Trial-level filters (``status``,
    ``phase``) describe the trial and never confirm that an individual centre has
    an open place.
    """
    filters = _build_filters(
        city=city,
        state_=state,
        country=country,
        postal_code=postal_code,
        registry_source=registry_source,
        recruitment_status=recruitment_status,
        phase=phase,
        verification_status=verification_status,
        has_coordinates=has_coordinates,
    )
    return service.list_sites(filters, page=page, page_size=page_size)


@router.get(
    "/nearby",
    response_model=NearbySitesResponse,
    summary="Find research centres near explicit coordinates",
)
def nearby_sites(
    latitude: float = Query(..., ge=-90, le=90, description="User-supplied latitude (WGS84)."),
    longitude: float = Query(..., ge=-180, le=180, description="User-supplied longitude (WGS84)."),
    radius_km: float | None = Query(
        default=None, gt=0, description="Search radius in kilometres (clamped to the server max)."
    ),
    limit: int | None = Query(default=None, ge=1, le=500),
    city: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=120),
    country: str | None = Query(default=None, max_length=120),
    recruitment_status: RecruitmentStatus | None = Query(default=None, alias="status"),
    phase: str | None = Query(default=None, max_length=64),
    verification_status: SiteVerificationStatus | None = Query(default=None),
    settings: Settings = Depends(get_settings),
    service: SiteService = Depends(get_site_service),
) -> NearbySitesResponse:
    """Return research centres within a radius of the caller's coordinates.

    The coordinates are supplied explicitly by the user (e.g. from a chosen city
    or an opt-in device location). The server's own location is never substituted.
    Only sites with known coordinates can be returned; sites without coordinates
    are excluded rather than assigned a guessed position.
    """
    if not is_valid_coordinates(latitude, longitude):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Latitude must be in [-90, 90] and longitude in [-180, 180].",
        )
    resolved_radius = clamp_radius_km(
        radius_km,
        default=settings.site_default_search_radius_km,
        maximum=settings.site_max_search_radius_km,
    )
    resolved_limit = limit or settings.site_nearby_default_limit
    resolved_limit = max(1, min(resolved_limit, settings.site_nearby_max_limit))
    filters = _build_filters(
        city=city,
        state_=state,
        country=country,
        postal_code=None,
        registry_source=None,
        recruitment_status=recruitment_status,
        phase=phase,
        verification_status=verification_status,
        has_coordinates=True,
    )
    return service.nearby(
        latitude=latitude,
        longitude=longitude,
        radius_km=resolved_radius,
        filters=filters,
        limit=resolved_limit,
    )


@router.get(
    "/verification-states",
    response_model=list[SiteVerificationStateInfo],
    summary="Describe the site verification states",
)
def verification_states() -> list[SiteVerificationStateInfo]:
    """Return the meaning of every site verification state (documentation)."""
    return [
        SiteVerificationStateInfo(status=state, meaning=meaning)
        for state, meaning in SITE_VERIFICATION_STATE_MEANINGS.items()
    ]


@router.get(
    "/{site_id}",
    response_model=ResearchSiteResponse,
    summary="Get a research centre by id",
)
def get_site(
    site_id: str,
    service: SiteService = Depends(get_site_service),
) -> ResearchSiteResponse:
    """Return one research centre, including its verification status and address."""
    site = service.get_site(site_id)
    if site is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research centre '{site_id}' not found.",
        )
    return site


@router.get(
    "/{site_id}/trials",
    response_model=SiteTrialsResponse,
    summary="List trials associated with a research centre",
)
def get_site_trials(
    site_id: str,
    service: SiteService = Depends(get_site_service),
) -> SiteTrialsResponse:
    """Return the trial(s) associated with a research centre."""
    result = service.trials_for_site(site_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research centre '{site_id}' not found.",
        )
    return result


@router.post(
    "/{site_id}/verification",
    response_model=ResearchSiteResponse,
    summary="(Authorised) update a research centre's verification state",
    dependencies=[Depends(require_admin_access)],
)
def update_site_verification(
    site_id: str,
    payload: SiteVerificationUpdateRequest,
    service: SiteService = Depends(get_site_service),
) -> ResearchSiteResponse:
    """Update a site's verification state.

    Restricted to authorised operators (administrative key). Changing the
    verification state records the method, source and timestamp of the
    confirmation; it does not confirm hospital-level participant availability,
    which is tracked separately and remains UNVERIFIED unless independently
    confirmed.
    """
    site = service.update_verification(
        site_id,
        verification_status=payload.verification_status,
        verification_method=payload.verification_method,
        verification_source=payload.verification_source,
    )
    if site is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research centre '{site_id}' not found.",
        )
    return site
