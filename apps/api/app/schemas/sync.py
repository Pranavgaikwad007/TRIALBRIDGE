"""Pydantic schemas for administrative synchronization requests and responses."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import RecruitmentStatus


class ClinicalTrialsSyncRequest(BaseModel):
    """Request parameters for syncing studies from ClinicalTrials.gov API v2."""

    condition: str | None = Field(
        default=None,
        max_length=200,
        description="Condition or disease query (mapped to `query.cond`).",
    )
    statuses: list[RecruitmentStatus] = Field(
        default_factory=list,
        description="Filter by official overall recruitment status values.",
    )
    country: str | None = Field(
        default=None,
        max_length=120,
        description="Country filter (mapped to `AREA[LocationCountry]`).",
    )
    location: str | None = Field(
        default=None,
        max_length=200,
        description="Free-text city/hospital/location filter (mapped to `query.locn`).",
    )
    query_term: str | None = Field(
        default=None,
        max_length=200,
        description="Optional general full-text query (mapped to `query.term`).",
    )
    page_size: int = Field(default=25, ge=1, le=200)
    max_studies: int = Field(default=50, ge=1, le=1000)
    max_pages: int = Field(default=5, ge=1, le=50)

    @field_validator("condition", "country", "location", "query_term", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None


class SyncRunResponse(BaseModel):
    """Outcome summary returned after executing a synchronization run."""

    sync_run_id: str
    registry_code: str
    status: str
    trigger: str = "MANUAL"
    started_at: datetime
    completed_at: datetime | None = None
    fetched_count: int
    inserted_count: int
    updated_count: int
    unchanged_count: int
    failed_count: int
    pages_fetched: int
    error_message: str | None = None


class SyncRunRequest(BaseModel):
    """Request body for an on-demand administrative synchronization run."""

    registry_code: str = Field(default="clinicaltrials_gov", max_length=50)
    incremental: bool = Field(
        default=True,
        description="Use the registry's last-successful-sync watermark when true.",
    )
    condition: str | None = Field(default=None, max_length=200)
    statuses: list[RecruitmentStatus] = Field(default_factory=list)
    country: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=200)
    query_term: str | None = Field(default=None, max_length=200)
    updated_since: date | None = Field(
        default=None,
        description="Explicit lower bound on registry last-updated date (overrides watermark).",
    )
    page_size: int | None = Field(default=None, ge=1, le=1000)
    max_studies: int | None = Field(default=None, ge=1, le=5000)
    max_pages: int | None = Field(default=None, ge=1, le=200)

    @field_validator("condition", "country", "location", "query_term", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    @field_validator("registry_code", mode="before")
    @classmethod
    def normalize_registry_code(cls, value: object) -> str:
        return str(value).strip().lower()


class SyncRunDetail(BaseModel):
    """Full record of a synchronization run for administrative history views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    registry_code: str
    status: str
    trigger: str
    query_params: dict[str, Any]
    started_at: datetime
    completed_at: datetime | None = None
    fetched_count: int
    inserted_count: int
    updated_count: int
    unchanged_count: int
    failed_count: int
    pages_fetched: int
    error_message: str | None = None


class SyncErrorDetail(BaseModel):
    """Detailed record of an ingestion or normalization failure."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    sync_run_id: str
    registry_code: str | None = None
    registry_id: str | None = None
    stage: str
    error_type: str
    error_message: str
    occurred_at: datetime


class RegistrySyncStatus(BaseModel):
    """Per-registry synchronization health and declared adapter capabilities."""

    code: str
    display_name: str
    base_url: str
    integration_status: str
    is_enabled: bool
    notes: str | None = None
    trial_count: int
    capabilities: list[str] = Field(default_factory=list)
    unsupported_operations: list[str] = Field(default_factory=list)
    limitations: str | None = None
    last_successful_sync_at: datetime | None = None
    last_sync_attempt_at: datetime | None = None
    last_error_message: str | None = None
    latest_run: SyncRunDetail | None = None


class SyncStatusResponse(BaseModel):
    """Overall synchronization monitoring snapshot, including scheduler configuration."""

    scheduler_enabled: bool
    scheduler_timezone: str
    schedules: dict[str, str] = Field(default_factory=dict)
    registries: list[RegistrySyncStatus] = Field(default_factory=list)


class SyncHistoryResponse(BaseModel):
    """Recent synchronization runs across registries."""

    total: int
    runs: list[SyncRunDetail] = Field(default_factory=list)


class SyncErrorListResponse(BaseModel):
    """Recent synchronization failures across registries."""

    total: int
    errors: list[SyncErrorDetail] = Field(default_factory=list)
