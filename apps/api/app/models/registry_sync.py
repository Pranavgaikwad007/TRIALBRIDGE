"""SQLAlchemy ORM models for registry metadata, sync runs, and failures."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, generate_uuid, utc_now
from app.models.enums import RegistryIntegrationStatus, SyncRunStatus, SyncTrigger


class RegistrySource(Base, TimestampMixin):
    """Metadata and synchronization watermark for each external registry."""

    __tablename__ = "registry_sources"

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    integration_status: Mapped[str] = mapped_column(
        String(40),
        default=RegistryIntegrationStatus.ACTIVE.value,
        nullable=False,
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_successful_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    sync_runs: Mapped[list[SyncRun]] = relationship(
        back_populates="registry_source",
        cascade="all, delete-orphan",
        order_by="SyncRun.started_at.desc()",
    )


class SyncRun(Base):
    """Tracks each clinical trial ingestion execution."""

    __tablename__ = "sync_runs"
    __table_args__ = (
        Index("ix_sync_runs_registry_code", "registry_code"),
        Index("ix_sync_runs_started_at", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    registry_code: Mapped[str] = mapped_column(
        String(50), ForeignKey("registry_sources.code", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(40), default=SyncRunStatus.RUNNING.value, nullable=False
    )
    trigger: Mapped[str] = mapped_column(
        String(20), default=SyncTrigger.MANUAL.value, nullable=False
    )
    query_params: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    inserted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unchanged_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pages_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    registry_source: Mapped[RegistrySource] = relationship(back_populates="sync_runs")
    failures: Mapped[list[SyncFailure]] = relationship(
        back_populates="sync_run",
        cascade="all, delete-orphan",
    )


class SyncFailure(Base):
    """Detailed record of an ingestion, validation, or normalization failure."""

    __tablename__ = "sync_failures"
    __table_args__ = (
        Index("ix_sync_failures_sync_run_id", "sync_run_id"),
        Index("ix_sync_failures_registry_id", "registry_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    sync_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sync_runs.id", ondelete="CASCADE"), nullable=False
    )
    registry_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    error_type: Mapped[str] = mapped_column(String(120), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_excerpt: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    sync_run: Mapped[SyncRun] = relationship(back_populates="failures")
