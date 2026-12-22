"""Patient profile and patient-to-trial matching endpoints.

Access control: every route is guarded by :func:`require_patient_access`, which
enforces a patient-data API key **separate** from the administrative key so
patient information can be scoped independently (least privilege).

Privacy and safety:

- Development and test data must be synthetic; never submit real patient data.
- Medical information is never logged. Error responses are deliberately generic.
- Results are information comparisons against published criteria. They are never
  a diagnosis, a treatment recommendation, or a declaration of clinical
  eligibility, and no percentage is presented as a probability of eligibility.

Limitation: TrialBridge does not yet implement per-user identity or per-profile
authorization, so these endpoints are NOT production-ready. See the privacy and
security documentation before exposing them.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_eligibility_matching_service, get_patient_profile_service
from app.core.config import Settings, get_settings
from app.core.security import require_patient_access
from app.schemas.eligibility import (
    PatientMatchHistoryResponse,
    PatientMatchRequest,
    PatientMatchResponse,
)
from app.schemas.patient import PatientProfileCreate, PatientProfileDetailResponse
from app.services.eligibility_matching_service import EligibilityMatchingError
from app.services.hybrid_search_service import HybridSearchConfigError, HybridSearchFilters
from app.services.patient_service import PatientProfileLimitError, PatientProfileService

router = APIRouter(
    prefix="/patients",
    tags=["patients"],
    dependencies=[Depends(require_patient_access)],
)


@router.post(
    "",
    response_model=PatientProfileDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a structured patient profile",
)
def create_patient(
    payload: PatientProfileCreate,
    service: PatientProfileService = Depends(get_patient_profile_service),
) -> PatientProfileDetailResponse:
    """Create a patient profile from synthetic/authorised, sourced facts.

    Every fact must carry an explicit source; omitted information is preserved as
    missing and is never treated as evidence that a condition is absent.
    """
    try:
        return service.create_profile(payload)
    except PatientProfileLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


@router.get(
    "/{patient_id}",
    response_model=PatientProfileDetailResponse,
    summary="Get a patient profile and its sourced facts",
)
def get_patient(
    patient_id: str,
    service: PatientProfileService = Depends(get_patient_profile_service),
) -> PatientProfileDetailResponse:
    """Return a single patient profile by id (least privilege: by id only)."""
    profile = service.get_profile(patient_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found."
        )
    return profile


@router.post(
    "/{patient_id}/match",
    response_model=PatientMatchResponse,
    summary="Match a patient profile against relevant clinical trials",
)
def match_patient(
    patient_id: str,
    payload: PatientMatchRequest | None = None,
    settings: Settings = Depends(get_settings),
    service: PatientProfileService = Depends(get_patient_profile_service),
    matching=Depends(get_eligibility_matching_service),
) -> PatientMatchResponse:
    """Discover relevant trials and return explainable, criterion-level results.

    Trial discovery uses the existing hybrid search engine, so only relevant
    trials are evaluated. Each criterion is compared deterministically and
    reported as MATCH, DOES_NOT_MATCH or UNKNOWN with its supporting evidence.
    Every run is stored so evaluation history is preserved.
    """
    if not settings.matching_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Patient matching is disabled by configuration.",
        )
    if service.get_profile(patient_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found."
        )

    body = payload or PatientMatchRequest()
    filters = HybridSearchFilters(
        recruitment_status=body.recruitment_status.value if body.recruitment_status else None,
        country=body.country,
        city=body.city,
        study_phase=body.phase,
        condition=body.condition,
    )
    try:
        return matching.match(
            patient_id,
            query=body.query,
            limit=body.limit,
            filters=filters,
            use_llm=body.use_llm,
        )
    except EligibilityMatchingError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found."
        ) from exc
    except HybridSearchConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc


@router.get(
    "/{patient_id}/matches",
    response_model=PatientMatchHistoryResponse,
    summary="List stored evaluations for a patient profile",
)
def list_patient_matches(
    patient_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: PatientProfileService = Depends(get_patient_profile_service),
    matching=Depends(get_eligibility_matching_service),
) -> PatientMatchHistoryResponse:
    """Return the patient's stored evaluations, newest first (evaluation history)."""
    if service.get_profile(patient_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found."
        )
    return matching.history(patient_id, limit=limit, offset=offset)
