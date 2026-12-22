"""Pydantic schemas for registry status reporting."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class SyncRunSummary(BaseModel):
    """Summary of an ingestion run."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    registry_code: str
    status: str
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


class RegistryStatusResponse(BaseModel):
    """Operational and synchronization status of a trial registry source."""

    code: str
    display_name: str
    base_url: str
    integration_status: str
    is_enabled: bool
    notes: str | None = None
    trial_count: int
    last_successful_sync_at: datetime | None = None
    last_sync_attempt_at: datetime | None = None
    last_error_message: str | None = None
    latest_run: SyncRunSummary | None = None
