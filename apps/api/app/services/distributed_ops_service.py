"""Phase 19: Persistent distributed worker heartbeats, incidents, alerts, and jobs."""

from __future__ import annotations

import logging
import socket
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.operations import (
    OperationalAlertState,
    OperationalIncident,
    OperationalIncidentEvent,
    WorkerHeartbeatRecord,
    WorkerJobExecution,
)

logger = logging.getLogger(__name__)

WorkerHealthState = Literal["RUNNING", "DELAYED", "UNHEALTHY", "MISSING"]
IncidentSeverity = Literal["SEV-1", "SEV-2", "SEV-3", "SEV-4"]
IncidentStatus = Literal["OPEN", "ACKNOWLEDGED", "INVESTIGATING", "MITIGATED", "RESOLVED"]


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def classify_heartbeat_age(
    *,
    scheduler_running: bool,
    last_heartbeat_at: datetime | None,
    running_max_seconds: int = 120,
    delayed_max_seconds: int = 300,
    now: datetime | None = None,
) -> tuple[WorkerHealthState, float | None]:
    ts = _as_utc(last_heartbeat_at)
    if ts is None:
        return "MISSING", None
    age = round(((now or utc_now()) - ts).total_seconds(), 1)
    if not scheduler_running:
        return "UNHEALTHY", age
    if age <= running_max_seconds:
        return "RUNNING", age
    if age <= delayed_max_seconds:
        return "DELAYED", age
    return "UNHEALTHY", age


class DistributedWorkerService:
    """Persists multi-worker heartbeats and durable job execution history."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def upsert_heartbeat(
        self,
        *,
        worker_id: str,
        service_name: str = "trialbridge-sync-worker",
        worker_version: str = "0.1.0",
        scheduler_running: bool,
        current_job: str | None = None,
        last_successful_job_at: datetime | None = None,
        hostname: str | None = None,
    ) -> WorkerHeartbeatRecord:
        now = utc_now()
        row = self._db.get(WorkerHeartbeatRecord, worker_id)
        safe_host = (hostname or socket.gethostname())[:160]
        if row is None:
            row = WorkerHeartbeatRecord(
                worker_id=worker_id[:120],
                service_name=service_name[:100],
                hostname=safe_host,
                worker_version=worker_version[:40],
                scheduler_running=scheduler_running,
                current_job=current_job[:120] if current_job else None,
                last_heartbeat_at=now,
                last_successful_job_at=last_successful_job_at,
            )
            self._db.add(row)
        else:
            row.service_name = service_name[:100]
            row.hostname = safe_host
            row.worker_version = worker_version[:40]
            row.scheduler_running = scheduler_running
            row.current_job = current_job[:120] if current_job else None
            row.last_heartbeat_at = now
            if last_successful_job_at is not None:
                row.last_successful_job_at = last_successful_job_at
        self._db.commit()
        self._db.refresh(row)
        return row

    def list_heartbeats(self, *, now: datetime | None = None) -> list[dict[str, Any]]:
        rows = self._db.scalars(
            select(WorkerHeartbeatRecord).order_by(WorkerHeartbeatRecord.last_heartbeat_at.desc())
        ).all()
        result: list[dict[str, Any]] = []
        for row in rows:
            state, age = classify_heartbeat_age(
                scheduler_running=row.scheduler_running,
                last_heartbeat_at=row.last_heartbeat_at,
                now=now,
            )
            result.append(
                {
                    "worker_id": row.worker_id,
                    "service_name": row.service_name,
                    "hostname": row.hostname,
                    "worker_version": row.worker_version,
                    "scheduler_running": row.scheduler_running,
                    "current_job": row.current_job,
                    "status": state,
                    "age_seconds": age,
                    "last_heartbeat_at": _as_utc(row.last_heartbeat_at),
                    "last_successful_job_at": _as_utc(row.last_successful_job_at),
                }
            )
        return result

    def record_job_start(
        self,
        *,
        job_type: str,
        worker_id: str,
        affected_registry: str | None = None,
        retry_count: int = 0,
    ) -> WorkerJobExecution:
        job = WorkerJobExecution(
            job_type=job_type[:80],
            worker_id=worker_id[:120],
            affected_registry=affected_registry[:64] if affected_registry else None,
            status="RUNNING",
            retry_count=retry_count,
            started_at=utc_now(),
        )
        self._db.add(job)
        self._db.commit()
        self._db.refresh(job)
        return job

    def record_job_finish(
        self,
        job_id: str,
        *,
        status: str,
        duration_ms: float | None = None,
        error_category: str | None = None,
    ) -> WorkerJobExecution | None:
        job = self._db.get(WorkerJobExecution, job_id)
        if job is None:
            return None
        job.status = status[:32]
        job.completed_at = utc_now()
        job.duration_ms = round(duration_ms, 2) if duration_ms is not None else None
        job.error_category = error_category[:80] if error_category else None
        self._db.commit()
        self._db.refresh(job)
        return job

    def list_recent_jobs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._db.scalars(
            select(WorkerJobExecution)
            .order_by(WorkerJobExecution.started_at.desc())
            .limit(max(1, min(limit, 200)))
        ).all()
        return [
            {
                "job_id": r.job_id,
                "job_type": r.job_type,
                "worker_id": r.worker_id,
                "affected_registry": r.affected_registry,
                "status": r.status,
                "retry_count": r.retry_count,
                "duration_ms": r.duration_ms,
                "error_category": r.error_category,
                "started_at": _as_utc(r.started_at),
                "completed_at": _as_utc(r.completed_at),
            }
            for r in rows
        ]


class PersistentIncidentService:
    """PostgreSQL-backed incident lifecycle with immutable transition events."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        title: str,
        severity: IncidentSeverity,
        affected_service: str,
        description: str,
        actor_id: str | None = None,
        assigned_operator: str | None = None,
    ) -> dict[str, Any]:
        inc_id = f"INC-{uuid4().hex[:8].upper()}"
        now = utc_now()
        inc = OperationalIncident(
            incident_id=inc_id,
            title=title.strip()[:200],
            severity=severity,
            affected_service=affected_service.strip()[:100],
            description=description.strip()[:2000],
            status="OPEN",
            assigned_operator=assigned_operator,
            detected_at=now,
        )
        event = OperationalIncidentEvent(
            incident_id=inc_id,
            actor_id=actor_id,
            previous_status=None,
            new_status="OPEN",
            note="Incident created",
        )
        self._db.add(inc)
        self._db.add(event)
        self._db.commit()
        self._db.refresh(inc)
        return self._serialize(inc)

    def list_incidents(
        self,
        *,
        status: str | None = None,
        severity: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        stmt = select(OperationalIncident).order_by(OperationalIncident.detected_at.desc())
        if status:
            stmt = stmt.where(OperationalIncident.status == status)
        if severity:
            stmt = stmt.where(OperationalIncident.severity == severity)
        rows = self._db.scalars(stmt.limit(max(1, min(limit, 200)))).all()
        return [self._serialize(row) for row in rows]

    def update(
        self,
        incident_id: str,
        *,
        actor_id: str | None = None,
        status: IncidentStatus | None = None,
        assigned_operator: str | None = None,
        resolution_notes: str | None = None,
    ) -> dict[str, Any] | None:
        inc = self._db.get(OperationalIncident, incident_id)
        if inc is None:
            return None
        prev_status = inc.status
        now = utc_now()
        if status is not None:
            inc.status = status
            if status == "ACKNOWLEDGED" and inc.acknowledged_at is None:
                inc.acknowledged_at = now
            if status == "RESOLVED" and inc.resolved_at is None:
                inc.resolved_at = now
            if status == "OPEN" and prev_status == "RESOLVED":
                inc.resolved_at = None
        if assigned_operator is not None:
            inc.assigned_operator = assigned_operator
        if resolution_notes is not None:
            inc.resolution_notes = resolution_notes[:2000]

        if status is not None and status != prev_status:
            self._db.add(
                OperationalIncidentEvent(
                    incident_id=inc.incident_id,
                    actor_id=actor_id,
                    previous_status=prev_status,
                    new_status=status,
                    note=resolution_notes[:1000] if resolution_notes else None,
                )
            )
        self._db.commit()
        self._db.refresh(inc)
        return self._serialize(inc)

    def list_events(self, incident_id: str) -> list[dict[str, Any]]:
        rows = self._db.scalars(
            select(OperationalIncidentEvent)
            .where(OperationalIncidentEvent.incident_id == incident_id)
            .order_by(OperationalIncidentEvent.created_at.asc())
        ).all()
        return [
            {
                "id": e.id,
                "incident_id": e.incident_id,
                "actor_id": e.actor_id,
                "previous_status": e.previous_status,
                "new_status": e.new_status,
                "note": e.note,
                "created_at": _as_utc(e.created_at),
            }
            for e in rows
        ]

    def active_count(self) -> int:
        return int(
            self._db.scalar(
                select(func.count())
                .select_from(OperationalIncident)
                .where(OperationalIncident.status != "RESOLVED")
            )
            or 0
        )

    @staticmethod
    def _serialize(inc: OperationalIncident) -> dict[str, Any]:
        return {
            "incident_id": inc.incident_id,
            "title": inc.title,
            "severity": inc.severity,
            "affected_service": inc.affected_service,
            "description": inc.description,
            "status": inc.status,
            "assigned_operator": inc.assigned_operator,
            "resolution_notes": inc.resolution_notes,
            "detected_at": _as_utc(inc.detected_at),
            "acknowledged_at": _as_utc(inc.acknowledged_at),
            "resolved_at": _as_utc(inc.resolved_at),
        }


class DistributedAlertService:
    """Shared DB-backed alert deduplication, cooldown suppression, and recovery."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def emit(
        self,
        *,
        alert_key: str,
        severity: IncidentSeverity,
        affected_service: str,
        summary: str,
        cooldown_seconds: int = 300,
        now: datetime | None = None,
    ) -> bool:
        ts = now or utc_now()
        row = self._db.get(OperationalAlertState, alert_key)
        should_notify = False

        if row is None:
            row = OperationalAlertState(
                alert_key=alert_key[:160],
                severity=severity,
                affected_service=affected_service[:100],
                summary=summary[:300],
                is_active=True,
                cooldown_seconds=cooldown_seconds,
                occurrence_count=1,
                first_seen_at=ts,
                last_seen_at=ts,
                last_notified_at=ts,
                resolved_at=None,
            )
            self._db.add(row)
            should_notify = True
        else:
            row.last_seen_at = ts
            row.occurrence_count += 1
            row.severity = severity
            row.summary = summary[:300]
            last_notif = _as_utc(row.last_notified_at)
            cooldown_elapsed = (
                last_notif is None or (ts - last_notif).total_seconds() >= row.cooldown_seconds
            )
            if not row.is_active or cooldown_elapsed:
                row.is_active = True
                row.resolved_at = None
                row.last_notified_at = ts
                should_notify = True

        self._db.commit()
        return should_notify

    def resolve(self, *, alert_key: str, now: datetime | None = None) -> bool:
        row = self._db.get(OperationalAlertState, alert_key)
        if row is None or not row.is_active:
            return False
        row.is_active = False
        row.resolved_at = now or utc_now()
        self._db.commit()
        return True

    def list_alerts(self, *, active_only: bool = False) -> list[dict[str, Any]]:
        stmt = select(OperationalAlertState).order_by(OperationalAlertState.last_seen_at.desc())
        if active_only:
            stmt = stmt.where(OperationalAlertState.is_active.is_(True))
        rows = self._db.scalars(stmt).all()
        return [
            {
                "alert_key": r.alert_key,
                "severity": r.severity,
                "affected_service": r.affected_service,
                "summary": r.summary,
                "is_active": r.is_active,
                "occurrence_count": r.occurrence_count,
                "cooldown_seconds": r.cooldown_seconds,
                "first_seen_at": _as_utc(r.first_seen_at),
                "last_seen_at": _as_utc(r.last_seen_at),
                "last_notified_at": _as_utc(r.last_notified_at),
                "resolved_at": _as_utc(r.resolved_at),
            }
            for r in rows
        ]
