"""Pydantic schemas for administrative synchronization requests and responses."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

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
    started_at: datetime
    completed_at: datetime | None = None
    fetched_count: int
    inserted_count: int
    updated_count: int
    unchanged_count: int
    failed_count: int
    pages_fetched: int
    error_message: str | None = None
