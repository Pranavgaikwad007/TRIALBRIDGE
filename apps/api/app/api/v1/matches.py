"""Explainable match-evaluation detail endpoints.

Access control mirrors the patient endpoints: a patient-data API key
(``X-Patient-API-Key``) is required, enforced by :func:`require_patient_access`.
An evaluation belongs to a patient profile, so it is protected by the same
patient-data scope (least privilege).

The response is a transparent, criterion-by-criterion explanation of an
informational comparison. It is never a diagnosis, a treatment recommendation,
or a declaration of clinical eligibility.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Security, status
from sqlalchemy.orm import Session

from app.api.deps import get_eligibility_matching_service
from app.core.auth_deps import (
    AuthenticatedUser,
    can_access_patient_profile,
    get_optional_user,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import patient_api_key_header, require_patient_access
from app.models.eligibility import EligibilityEvaluation, PatientProfile
from app.models.enums import AuditOutcome
from app.schemas.eligibility import MatchEvaluationDetailResponse
from app.services.audit_service import AuditService

router = APIRouter(
    prefix="/matches",
    tags=["patients"],
)


@router.get(
    "/{evaluation_id}",
    response_model=MatchEvaluationDetailResponse,
    summary="Get the full detail of a stored match evaluation",
)
def get_match_evaluation(
    evaluation_id: str,
    current: AuthenticatedUser | None = Depends(get_optional_user),
    api_key: str | None = Security(patient_api_key_header),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    matching=Depends(get_eligibility_matching_service),
) -> MatchEvaluationDetailResponse:
    """Return the full criterion-by-criterion explanation of one stored evaluation."""
    if current is None:
        require_patient_access(api_key=api_key, settings=settings)
    else:
        ev = db.get(EligibilityEvaluation, evaluation_id)
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found."
            )
        profile = db.get(PatientProfile, ev.patient_profile_id)
        allowed = profile is not None and can_access_patient_profile(
            db=db,
            current=current,
            owner_user_id=profile.owner_user_id,
            patient_profile_id=profile.id,
        )
        AuditService(db).record(
            action="match.evaluation_read",
            resource_type="eligibility_evaluation",
            resource_id=evaluation_id,
            actor_id=current.user.id,
            actor_role=current.role.value,
            outcome=AuditOutcome.SUCCESS if allowed else AuditOutcome.DENIED,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this evaluation.",
            )

    detail = matching.evaluation_detail(evaluation_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found."
        )
    return detail
