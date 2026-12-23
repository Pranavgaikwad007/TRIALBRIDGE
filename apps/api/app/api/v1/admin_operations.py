"""Phase 19: Administrator-only distributed observability, workers, alerts, and incidents."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auth_deps import AuthenticatedUser, require_roles
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.metrics import metrics
from app.models.enums import UserRole
from app.services.distributed_ops_service import (
    DistributedAlertService,
    DistributedWorkerService,
    IncidentSeverity,
    IncidentStatus,
    PersistentIncidentService,
)
from app.services.operations_service import classify_registry_health
from app.services.trial_service import TrialService

router = APIRouter(
    prefix="/admin/operations",
    tags=["admin-operations"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


class IncidentCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    severity: IncidentSeverity
    affected_service: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=3, max_length=2000)
    assigned_operator: str | None = Field(default=None, max_length=120)


class IncidentUpdateRequest(BaseModel):
    status: IncidentStatus | None = None
    assigned_operator: str | None = Field(default=None, max_length=120)
    resolution_notes: str | None = Field(default=None, max_length=2000)


@router.get("/overview", summary="Overall distributed platform health and metrics snapshot")
def operations_overview(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    redis_status = f"NOT_CONFIGURED ({settings.rate_limit_backend})"
    if (
        settings.rate_limit_enabled
        and settings.rate_limit_backend == "redis"
        and settings.redis_url
    ):
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(
                settings.redis_url, socket_connect_timeout=2, socket_timeout=2
            )
            client.ping()
            redis_status = "ok"
        except Exception:
            redis_status = "error"

    workers = DistributedWorkerService(db).list_heartbeats()
    primary_worker = (
        {"status": workers[0]["status"], "age_seconds": workers[0]["age_seconds"]}
        if workers
        else {"status": "MISSING", "age_seconds": None}
    )
    active_incidents = PersistentIncidentService(db).active_count()
    active_alerts = len(DistributedAlertService(db).list_alerts(active_only=True))

    return {
        "api_status": "ok",
        "database_status": db_status,
        "redis_status": redis_status,
        "vector_store_provider": settings.vector_store_provider,
        "error_tracking_provider": settings.error_tracking_provider,
        "worker": primary_worker,
        "workers": workers,
        # Explicitly distinguish instance-local vs shared distributed metrics.
        "metrics": metrics.snapshot(),
        "shared_metrics": {
            "worker_count": len(workers),
            "active_incidents": active_incidents,
            "active_alerts": active_alerts,
        },
        "deployment": {
            "environment": settings.app_env,
            "version": settings.app_version,
            "git_commit_sha": settings.git_commit_sha or "UNKNOWN",
        },
        "alerts_recorded": active_alerts,
    }


@router.get("/registry-health", summary="Registry synchronization health classification")
def registry_health(db: Session = Depends(get_db)) -> list[dict]:
    statuses = TrialService(db).get_registry_statuses()
    result: list[dict] = []
    for item in statuses:
        latest = item.latest_run
        state = classify_registry_health(
            is_enabled=item.is_enabled,
            integration_status=item.integration_status,
            last_successful_sync_at=item.last_successful_sync_at,
            last_run_status=latest.status if latest else None,
        )
        result.append(
            {
                "code": item.code,
                "display_name": item.display_name,
                "integration_status": item.integration_status,
                "health_state": state,
                "trial_count": item.trial_count,
                "last_successful_sync_at": item.last_successful_sync_at,
                "last_sync_attempt_at": item.last_sync_attempt_at,
                "last_error_message": item.last_error_message,
            }
        )
    return result


@router.get("/worker-health", summary="Multi-worker heartbeat states from shared DB")
def worker_health(db: Session = Depends(get_db)) -> dict:
    workers = DistributedWorkerService(db).list_heartbeats()
    primary = workers[0] if workers else None
    return {
        "status": primary["status"] if primary else "MISSING",
        "age_seconds": primary["age_seconds"] if primary else None,
        "workers": workers,
    }


@router.get("/jobs", summary="Recent durable worker job executions")
def worker_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict]:
    return DistributedWorkerService(db).list_recent_jobs(limit=limit)


@router.get("/alerts", summary="Shared operational alert states")
def list_alerts(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[dict]:
    return DistributedAlertService(db).list_alerts(active_only=active_only)


@router.get("/recent-errors", summary="Recent sanitized instance-local operational errors")
def recent_errors(limit: int = Query(default=50, ge=1, le=100)) -> list[dict]:
    return metrics.recent_errors(limit=limit)


@router.get(
    "/metrics",
    response_class=PlainTextResponse,
    summary="Prometheus-compatible instance-local metrics export (admin only)",
)
def prometheus_metrics() -> str:
    return metrics.render_prometheus()


@router.get("/incidents", summary="List persistent operational incidents")
def list_incidents(
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict]:
    return PersistentIncidentService(db).list_incidents(
        status=status_filter, severity=severity, limit=limit
    )


@router.post("/incidents", status_code=status.HTTP_201_CREATED, summary="Create an incident")
def create_incident(
    payload: IncidentCreateRequest,
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    return PersistentIncidentService(db).create(
        title=payload.title,
        severity=payload.severity,
        affected_service=payload.affected_service,
        description=payload.description,
        actor_id=current.user.id,
        assigned_operator=payload.assigned_operator or current.user.email,
    )


@router.patch("/incidents/{incident_id}", summary="Update a persistent incident")
def update_incident(
    incident_id: str,
    payload: IncidentUpdateRequest,
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    updated = PersistentIncidentService(db).update(
        incident_id,
        actor_id=current.user.id,
        status=payload.status,
        assigned_operator=payload.assigned_operator,
        resolution_notes=payload.resolution_notes,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return updated


@router.get("/incidents/{incident_id}/events", summary="Immutable incident event timeline")
def list_incident_events(incident_id: str, db: Session = Depends(get_db)) -> list[dict]:
    return PersistentIncidentService(db).list_events(incident_id)


@router.get("/pilot-readiness", summary="Explicit pilot readiness states (no invented scores)")
def pilot_readiness(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    from datetime import UTC, datetime

    from app.api.v1.pilot_feedback import feedback_store

    db_state = "READY"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_state = "BLOCKED"

    redis_state = "NOT_VERIFIED"
    if settings.rate_limit_enabled and settings.rate_limit_backend == "redis":
        if not settings.redis_url:
            redis_state = "BLOCKED"
        else:
            try:
                import redis  # type: ignore[import-not-found]

                client = redis.Redis.from_url(
                    settings.redis_url, socket_connect_timeout=2, socket_timeout=2
                )
                client.ping()
                redis_state = "READY"
            except Exception:
                redis_state = "BLOCKED"

    workers = DistributedWorkerService(db).list_heartbeats()
    worker_state = (
        "READY"
        if workers and workers[0]["status"] == "RUNNING"
        else ("NEEDS_ATTENTION" if workers else "NOT_VERIFIED")
    )
    active_incidents = PersistentIncidentService(db).active_count()
    incident_state = "NEEDS_ATTENTION" if active_incidents > 0 else "READY"
    open_feedback = len([f for f in feedback_store.list_all() if f["status"] == "NEW"])

    return {
        "checked_at": datetime.now(UTC).isoformat(),
        "states": {
            "api": "READY",
            "database": db_state,
            "redis": redis_state,
            "worker": worker_state,
            "incidents": incident_state,
            "email_delivery": "READY" if settings.email_provider == "smtp" else "NOT_VERIFIED",
        },
        "counts": {
            "active_incidents": active_incidents,
            "worker_count": len(workers),
            "new_feedback_items": open_feedback,
        },
        "overall_pilot_decision": "GO_SYNTHETIC_DATA_PILOT_ONLY",
    }
