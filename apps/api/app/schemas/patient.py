"""Pydantic schemas for structured patient profiles.

Synthetic-data rule: development and test fixtures MUST use synthetic profiles.
TrialBridge stores only the information needed to compare against published
registry criteria and does not require direct personal identifiers. Every
medical fact carries an explicit source and recording time.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import FactConfidence, FactSource, FactStatus, PatientFactType

PATIENT_DATA_NOTICE = (
    "TrialBridge is a clinical trial discovery and information-support platform. "
    "It is NOT a medical diagnosis or an eligibility authority, and it does not "
    "provide treatment recommendations. Any comparison of patient information to "
    "trial criteria is informational only; final eligibility is always determined "
    "by authorised clinical investigators. Development and test data must be "
    "synthetic; never submit real patient information."
)


class PatientFactCreate(BaseModel):
    """One medical fact supplied on a patient profile.

    ``source`` is mandatory: TrialBridge records where every fact came from and
    never treats an unstated assumption as a fact.
    """

    fact_type: PatientFactType
    code: str | None = Field(default=None, max_length=255)
    display: str | None = Field(default=None, max_length=2000)
    status: FactStatus = FactStatus.UNKNOWN

    value_numeric: float | None = None
    value_text: str | None = Field(default=None, max_length=500)
    unit: str | None = Field(default=None, max_length=40)

    onset_date: date | None = None
    duration_days: int | None = Field(default=None, ge=0, le=100000)
    measured_at: datetime | None = None

    source: FactSource
    source_detail: str | None = Field(default=None, max_length=512)
    confidence: FactConfidence = FactConfidence.UNKNOWN
    recorded_at: datetime | None = Field(
        default=None, description="When the information was recorded (defaults to now)."
    )
    notes: str | None = Field(default=None, max_length=2000)


class PatientProfileCreate(BaseModel):
    """Request body for creating a structured patient profile."""

    external_ref: str | None = Field(
        default=None,
        max_length=160,
        description="Optional pseudonymous reference supplied by the caller. Never a patient name.",
    )
    display_label: str | None = Field(
        default=None,
        max_length=200,
        description="Optional label for a synthetic/development profile.",
    )

    age_years: int | None = Field(default=None, ge=0, le=130)
    date_of_birth: date | None = None
    sex: str | None = Field(default=None, max_length=32)

    country: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=160)
    region: str | None = Field(default=None, max_length=160)

    source: FactSource = FactSource.SYNTHETIC
    notes: str | None = Field(default=None, max_length=2000)
    facts: list[PatientFactCreate] = Field(default_factory=list)


class PatientFactResponse(BaseModel):
    """A stored patient fact with its explicit provenance."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    fact_type: str
    code: str | None = None
    display: str | None = None
    status: str
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    unit_normalized: str | None = None
    onset_date: date | None = None
    duration_days: int | None = None
    measured_at: datetime | None = None
    source: str
    source_detail: str | None = None
    confidence: str
    recorded_at: datetime
    notes: str | None = None


class PatientProfileResponse(BaseModel):
    """Compact patient-profile representation (no medical facts inlined)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    external_ref: str | None = None
    display_label: str | None = None
    age_years: int | None = None
    date_of_birth: date | None = None
    sex: str | None = None
    country: str | None = None
    city: str | None = None
    region: str | None = None
    source: str
    notes: str | None = None
    profile_version: int
    fact_count: int = 0
    created_at: datetime
    updated_at: datetime


class PatientProfileDetailResponse(PatientProfileResponse):
    """A patient profile together with its sourced medical facts."""

    facts: list[PatientFactResponse] = Field(default_factory=list)
    notice: str = PATIENT_DATA_NOTICE


class PatientProfileListResponse(BaseModel):
    """Envelope for a list of patient profiles."""

    items: list[PatientProfileResponse] = Field(default_factory=list)
    total: int
    notice: str = PATIENT_DATA_NOTICE


__all__ = [
    "PATIENT_DATA_NOTICE",
    "PatientFactCreate",
    "PatientFactResponse",
    "PatientProfileCreate",
    "PatientProfileDetailResponse",
    "PatientProfileListResponse",
    "PatientProfileResponse",
]
