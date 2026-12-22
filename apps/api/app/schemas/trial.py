"""Pydantic schemas for normalized clinical trial records and API responses."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import FreshnessStatus, HospitalAvailabilityStatus, RecruitmentStatus


class ContactInfo(BaseModel):
    """Publicly provided study or site contact information."""

    name: str | None = None
    role: str | None = None
    phone: str | None = None
    phone_ext: str | None = None
    email: str | None = None


class NormalizedLocation(BaseModel):
    """Normalized hospital / research site representation."""

    facility_name: str | None = None
    # Street address lines where the registry publicly provides them.
    address_lines: list[str] = Field(default_factory=list)
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    registry_site_status: str | None = None
    hospital_availability_status: HospitalAvailabilityStatus = (
        HospitalAvailabilityStatus.UNVERIFIED
    )
    contacts: list[ContactInfo] = Field(default_factory=list)


class NormalizedTrial(BaseModel):
    """Internal normalized representation of a clinical trial from any registry."""

    registry_source: str
    registry_id: str
    secondary_ids: list[dict[str, Any]] = Field(default_factory=list)

    brief_title: str | None = None
    official_title: str
    brief_summary: str | None = None
    detailed_description: str | None = None

    conditions: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    interventions: list[dict[str, Any]] = Field(default_factory=list)

    study_type: str | None = None
    study_phase: str | None = None
    phases: list[str] = Field(default_factory=list)

    recruitment_status: RecruitmentStatus = RecruitmentStatus.UNKNOWN
    raw_status: str | None = None
    why_stopped: str | None = None

    eligibility_criteria_raw: str | None = None
    inclusion_criteria: list[str] = Field(default_factory=list)
    exclusion_criteria: list[str] = Field(default_factory=list)
    sex: str | None = None
    minimum_age: str | None = None
    maximum_age: str | None = None
    healthy_volunteers: bool | None = None
    std_ages: list[str] = Field(default_factory=list)

    enrollment_count: int | None = None
    enrollment_type: str | None = None

    lead_sponsor_name: str | None = None
    lead_sponsor_class: str | None = None
    collaborators: list[dict[str, Any]] = Field(default_factory=list)
    central_contacts: list[ContactInfo] = Field(default_factory=list)
    overall_officials: list[dict[str, Any]] = Field(default_factory=list)

    start_date: date | None = None
    start_date_raw: str | None = None
    start_date_type: str | None = None

    primary_completion_date: date | None = None
    primary_completion_date_raw: str | None = None
    primary_completion_date_type: str | None = None

    completion_date: date | None = None
    completion_date_raw: str | None = None
    completion_date_type: str | None = None

    registry_first_posted_date: date | None = None
    registry_last_updated_date: date | None = None
    registry_last_updated_raw: str | None = None
    registry_status_verified_date: str | None = None

    has_results: bool = False
    registry_url: str
    locations: list[NormalizedLocation] = Field(default_factory=list)
    content_hash: str
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class TrialLocationResponse(BaseModel):
    """API response schema for a study site location."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    site_key: str | None = None
    facility_name: str | None = None
    address_lines: list[str] = Field(default_factory=list)
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    registry_site_status: str | None = None
    hospital_availability_status: str
    availability_verified_at: datetime | None = None
    # Site-record verification state (NOT an availability signal).
    verification_status: str = "UNVERIFIED"
    verification_method: str | None = None
    verification_source: str | None = None
    verified_at: datetime | None = None
    registry_source: str | None = None
    source_url: str | None = None
    registry_last_updated_date: date | None = None
    geocode_status: str = "PENDING"
    contacts: list[dict[str, Any]] = Field(default_factory=list)


class TrialStatusHistoryResponse(BaseModel):
    """API response schema for recruitment status change history."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    previous_status: str | None = None
    new_status: str
    registry_last_updated_date: date | None = None
    note: str | None = None
    changed_at: datetime


class TrialChangeHistoryResponse(BaseModel):
    """API response schema for a tracked field-level change record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    field_name: str
    change_type: str
    previous_value: Any = None
    new_value: Any = None
    registry_last_updated_date: date | None = None
    detected_at: datetime


class TrialSourceResponse(BaseModel):
    """API response schema for one registry registration of a trial."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    registry_code: str
    registry_id: str
    source_url: str
    is_primary: bool
    source_last_updated_date: date | None = None
    first_seen_at: datetime
    last_seen_at: datetime


class TrialFreshnessResponse(BaseModel):
    """Internal data-freshness classification and provenance timestamps.

    These values describe how recently TrialBridge aligned the record with its
    source registry. They are NOT medical, recruitment, or participant-availability
    statuses and must never be presented as such.
    """

    status: FreshnessStatus
    explanation: str
    registry_last_updated_date: date | None = None
    registry_last_updated_raw: str | None = None
    last_checked_at: datetime
    last_successful_ingestion_at: datetime
    data_source: str
    source_url: str
    source_available: bool


class TrialSummaryResponse(BaseModel):
    """Compact trial record for list and search responses."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    registry_source: str
    registry_id: str
    official_title: str
    brief_title: str | None = None
    brief_summary: str | None = None
    conditions: list[str]
    study_type: str | None = None
    study_phase: str | None = None
    phases: list[str]
    recruitment_status: str
    raw_status: str | None = None
    countries: list[str] = Field(default_factory=list)
    location_count: int = 0
    hospital_availability_note: str = (
        "Hospital-level participant availability is UNVERIFIED unless confirmed "
        "through an authorised source."
    )
    start_date_raw: str | None = None
    completion_date_raw: str | None = None
    registry_last_updated_raw: str | None = None
    last_fetched_at: datetime
    registry_url: str
    freshness: TrialFreshnessResponse | None = None


class TrialDetailResponse(BaseModel):
    """Full normalized clinical trial response including sites and status history."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    registry_source: str
    registry_id: str
    secondary_ids: list[dict[str, Any]]
    official_title: str
    brief_title: str | None = None
    brief_summary: str | None = None
    detailed_description: str | None = None
    conditions: list[str]
    keywords: list[str]
    interventions: list[dict[str, Any]]
    study_type: str | None = None
    study_phase: str | None = None
    phases: list[str]
    recruitment_status: str
    raw_status: str | None = None
    why_stopped: str | None = None
    eligibility_criteria_raw: str | None = None
    inclusion_criteria: list[str]
    exclusion_criteria: list[str]
    sex: str | None = None
    minimum_age: str | None = None
    maximum_age: str | None = None
    healthy_volunteers: bool | None = None
    std_ages: list[str]
    enrollment_count: int | None = None
    enrollment_type: str | None = None
    lead_sponsor_name: str | None = None
    lead_sponsor_class: str | None = None
    collaborators: list[dict[str, Any]]
    central_contacts: list[dict[str, Any]]
    overall_officials: list[dict[str, Any]]
    start_date: date | None = None
    start_date_raw: str | None = None
    start_date_type: str | None = None
    primary_completion_date: date | None = None
    primary_completion_date_raw: str | None = None
    primary_completion_date_type: str | None = None
    completion_date: date | None = None
    completion_date_raw: str | None = None
    completion_date_type: str | None = None
    registry_first_posted_date: date | None = None
    registry_last_updated_date: date | None = None
    registry_last_updated_raw: str | None = None
    registry_status_verified_date: str | None = None
    has_results: bool
    registry_url: str
    last_fetched_at: datetime
    last_ingested_at: datetime
    content_hash: str
    locations: list[TrialLocationResponse] = Field(default_factory=list)
    status_history: list[TrialStatusHistoryResponse] = Field(default_factory=list)
    change_history: list[TrialChangeHistoryResponse] = Field(default_factory=list)
    sources: list[TrialSourceResponse] = Field(default_factory=list)
    freshness: TrialFreshnessResponse | None = None
