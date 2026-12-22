"""Consent management endpoints (independent purposes & withdrawal history)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth_deps import AuthenticatedUser, get_current_user
from app.core.database import get_db
from app.models.auth import ResearcherPatientGrant
from app.models.base import utc_now
from app.models.eligibility import PatientProfile
from app.models.enums import AuditOutcome, ConsentPurpose
from app.schemas.auth import (
    ConsentRecordResponse,
    ConsentStateSummary,
    ConsentUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.consent_service import ConsentService

router = APIRouter(prefix="/consent", tags=["consent"])


@router.get("", response_model=list[ConsentStateSummary])
def get_consent_states(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConsentStateSummary]:
    return ConsentService(db).current_states(current.user.id)


@router.get("/history", response_model=list[ConsentRecordResponse])
def get_consent_history(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConsentRecordResponse]:
    rows = ConsentService(db).history(current.user.id)
    return [
        ConsentRecordResponse(
            id=row.id,
            purpose=row.purpose,
            version=row.version,
            granted=row.granted,
            explanation=row.explanation,
            recorded_at=row.recorded_at,
        )
        for row in rows
    ]


@router.post("", response_model=ConsentRecordResponse, status_code=status.HTTP_201_CREATED)
def update_consent(
    payload: ConsentUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsentRecordResponse:
    record = ConsentService(db).record(
        user_id=current.user.id,
        purpose=payload.purpose,
        granted=payload.granted,
        version=payload.version,
    )

    # Withdrawing medical processing or research sharing immediately revokes
    # active researcher-access grants on the user's profiles.
    if not payload.granted and payload.purpose in {
        ConsentPurpose.MEDICAL_DATA_PROCESSING,
        ConsentPurpose.RESEARCH_SHARING,
    }:
        profile_ids = list(
            db.scalars(
                select(PatientProfile.id).where(PatientProfile.owner_user_id == current.user.id)
            ).all()
        )
        if profile_ids:
            grants = db.scalars(
                select(ResearcherPatientGrant).where(
                    ResearcherPatientGrant.patient_profile_id.in_(profile_ids),
                    ResearcherPatientGrant.revoked_at.is_(None),
                )
            ).all()
            now = utc_now()
            for grant in grants:
                grant.revoked_at = now
            db.commit()

    AuditService(db).record(
        action="consent.updated",
        resource_type="consent_record",
        resource_id=record.id,
        actor_id=current.user.id,
        actor_role=current.role.value,
        outcome=AuditOutcome.SUCCESS,
        auth_context={"purpose": payload.purpose.value, "granted": payload.granted},
    )
    return ConsentRecordResponse(
        id=record.id,
        purpose=record.purpose,
        version=record.version,
        granted=record.granted,
        explanation=record.explanation,
        recorded_at=record.recorded_at,
    )
