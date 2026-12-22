"""Shared pagination and health response schemas."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):  # noqa: UP046
    """Standard paginated list envelope."""

    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class HealthResponse(BaseModel):
    """Full health check response."""

    status: str
    service: str
    version: str
    environment: str
    database: str


class LivenessResponse(BaseModel):
    """Liveness probe — process is running."""

    status: str
    service: str
    version: str


class ReadinessResponse(BaseModel):
    """Readiness probe — service is ready to accept traffic."""

    status: str
    service: str
    version: str
    checks: dict[str, str] = Field(default_factory=dict)
