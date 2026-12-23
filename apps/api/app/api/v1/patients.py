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

Access control: interactive user routes enforce JWT identity, RBAC, and strict
profile ownership checks via ``app.core.auth_deps``; service-to-service callers
without a user session must supply the scoped ``X-Patient-API-Key`` header.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Security, status
from sqlalchemy.orm import Session

from app.api.deps import get_eligibility_matching_service, get_patient_profile_service
from app.core.auth_deps import (
    AuthenticatedUser,
    can_access_patient_profile,
    get_optional_user,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import patient_api_key_header, require_patient_access
from app.models.eligibility import PatientProfile
from app.models.enums import AuditOutcome
from app.schemas.eligibility import (
    PatientMatchHistoryResponse,
    PatientMatchRequest,
    PatientMatchResponse,
)
from app.schemas.patient import PatientProfileCreate, PatientProfileDetailResponse
from app.services.audit_service import AuditService
from app.services.eligibility_matching_service import EligibilityMatchingError
from app.services.hybrid_search_service import HybridSearchConfigError, HybridSearchFilters
from app.services.patient_service import PatientProfileLimitError, PatientProfileService

router = APIRouter(
    prefix="/patients",
    tags=["patients"],
)


def _authorize_patient_caller(
    *,
    current: AuthenticatedUser | None,
    api_key_guard_fn,
) -> None:
    """Accept either an authenticated user session OR the scoped patient API key."""
    if current is not None:
        return
    api_key_guard_fn()


def _enforce_profile_ownership(
    *,
    db: Session,
    current: AuthenticatedUser | None,
    patient_id: str,
    action: str,
) -> None:
    if current is None:
        return
    row = db.get(PatientProfile, patient_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found."
        )
    allowed = can_access_patient_profile(
        db=db,
        current=current,
        owner_user_id=row.owner_user_id,
        patient_profile_id=row.id,
    )
    AuditService(db).record(
        action=action,
        resource_type="patient_profile",
        resource_id=patient_id,
        actor_id=current.user.id,
        actor_role=current.role.value,
        outcome=AuditOutcome.SUCCESS if allowed else AuditOutcome.DENIED,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this patient profile.",
        )


@router.post(
    "",
    response_model=PatientProfileDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a structured patient profile",
)
def create_patient(
    payload: PatientProfileCreate,
    current: AuthenticatedUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: PatientProfileService = Depends(get_patient_profile_service),
    api_key: str | None = Security(patient_api_key_header),
) -> PatientProfileDetailResponse:
    """Create a patient profile from synthetic/authorised, sourced facts.

    Every fact must carry an explicit source; omitted information is preserved as
    missing and is never treated as evidence that a condition is absent.
    """
    if current is None:
        require_patient_access(api_key=api_key, settings=settings)
    try:
        profile = service.create_profile(payload)
        if current is not None:
            row = db.get(PatientProfile, profile.id)
            if row is not None:
                row.owner_user_id = current.user.id
                db.commit()
            AuditService(db).record(
                action="patient.profile_created",
                resource_type="patient_profile",
                resource_id=profile.id,
                actor_id=current.user.id,
                actor_role=current.role.value,
                outcome=AuditOutcome.SUCCESS,
            )
        return profile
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
    current: AuthenticatedUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: PatientProfileService = Depends(get_patient_profile_service),
    api_key: str | None = Security(patient_api_key_header),
) -> PatientProfileDetailResponse:
    """Return a single patient profile by id (enforces strict ownership for users)."""
    if current is None:
        require_patient_access(api_key=api_key, settings=settings)
    else:
        _enforce_profile_ownership(
            db=db, current=current, patient_id=patient_id, action="patient.profile_read"
        )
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
    current: AuthenticatedUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: PatientProfileService = Depends(get_patient_profile_service),
    matching=Depends(get_eligibility_matching_service),
    api_key: str | None = Security(patient_api_key_header),
) -> PatientMatchResponse:
    """Discover relevant trials and return explainable, criterion-level results.

    Trial discovery uses the existing hybrid search engine, so only relevant
    trials are evaluated. Each criterion is compared deterministically and
    reported as MATCH, DOES_NOT_MATCH or UNKNOWN with its supporting evidence.
    Every run is stored so evaluation history is preserved.
    """
    if current is None:
        require_patient_access(api_key=api_key, settings=settings)
    else:
        _enforce_profile_ownership(
            db=db, current=current, patient_id=patient_id, action="patient.match_run"
        )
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
    current: AuthenticatedUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    service: PatientProfileService = Depends(get_patient_profile_service),
    matching=Depends(get_eligibility_matching_service),
    api_key: str | None = Security(patient_api_key_header),
) -> PatientMatchHistoryResponse:
    """Return the patient's stored evaluations, newest first (evaluation history)."""
    if current is None:
        require_patient_access(api_key=api_key, settings=settings)
    else:
        _enforce_profile_ownership(
            db=db, current=current, patient_id=patient_id, action="patient.matches_read"
        )
    if service.get_profile(patient_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found."
        )
    return matching.history(patient_id, limit=limit, offset=offset)
