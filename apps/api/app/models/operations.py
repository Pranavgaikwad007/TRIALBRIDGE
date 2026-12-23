"""Phase 19: Persistent distributed operations, incidents, alerts, and worker models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, generate_uuid, utc_now


class OperationalIncident(Base, TimestampMixin):
    """Durable operational incident record (strictly separate from patient data)."""

    __tablename__ = "operational_incidents"
    __table_args__ = (
        Index("ix_op_incidents_status", "status"),
        Index("ix_op_incidents_severity", "severity"),
        Index("ix_op_incidents_service", "affected_service"),
        Index("ix_op_incidents_detected_at", "detected_at"),
    )

    incident_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    affected_service: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    assigned_operator: Mapped[str | None] = mapped_column(String(160), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OperationalIncidentEvent(Base):
    """Immutable state-transition event record for an operational incident."""

    __tablename__ = "operational_incident_events"
    __table_args__ = (
        Index("ix_op_inc_events_incident_id", "incident_id"),
        Index("ix_op_inc_events_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("operational_incidents.incident_id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class OperationalAlertState(Base, TimestampMixin):
    """Shared alert deduplication, cooldown, and recovery state."""

    __tablename__ = "operational_alert_states"
    __table_args__ = (
        Index("ix_op_alerts_active", "is_active"),
        Index("ix_op_alerts_service", "affected_service"),
    )

    alert_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    affected_service: Mapped[str] = mapped_column(String(100), nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WorkerHeartbeatRecord(Base, TimestampMixin):
    """Durable multi-worker heartbeat table readable across Render services."""

    __tablename__ = "worker_heartbeats"
    __table_args__ = (Index("ix_worker_hb_last_heartbeat", "last_heartbeat_at"),)

    worker_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    service_name: Mapped[str] = mapped_column(
        String(100), nullable=False, default="trialbridge-sync-worker"
    )
    hostname: Mapped[str | None] = mapped_column(String(160), nullable=True)
    worker_version: Mapped[str] = mapped_column(String(40), nullable=False, default="0.1.0")
    scheduler_running: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    current_job: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_successful_job_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class WorkerJobExecution(Base):
    """Durable worker job execution history for operational observability."""

    __tablename__ = "worker_job_executions"
    __table_args__ = (
        Index("ix_worker_jobs_worker_id", "worker_id"),
        Index("ix_worker_jobs_started_at", "started_at"),
        Index("ix_worker_jobs_status", "status"),
    )

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    job_type: Mapped[str] = mapped_column(String(80), nullable=False)
    worker_id: Mapped[str] = mapped_column(String(120), nullable=False)
    affected_registry: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="RUNNING")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
