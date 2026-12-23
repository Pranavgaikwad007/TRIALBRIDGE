"""Phase 18: Administrator-only observability, health, metrics, and incident endpoints."""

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
from app.services.operations_service import (
    IncidentSeverity,
    IncidentStatus,
    alerting_service,
    classify_registry_health,
    incident_store,
    read_worker_heartbeat,
)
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


@router.get("/overview", summary="Overall platform health and reliability snapshot")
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

    return {
        "api_status": "ok",
        "database_status": db_status,
        "redis_status": redis_status,
        "vector_store_provider": settings.vector_store_provider,
        "error_tracking_provider": settings.error_tracking_provider,
        "worker": read_worker_heartbeat(),
        "metrics": metrics.snapshot(),
        "deployment": {
            "environment": settings.app_env,
            "version": settings.app_version,
            "git_commit_sha": settings.git_commit_sha or "UNKNOWN",
        },
        "alerts_recorded": len(alerting_service.history),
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


@router.get("/worker-health", summary="Dedicated sync worker heartbeat state")
def worker_health() -> dict:
    return read_worker_heartbeat()


@router.get("/recent-errors", summary="Recent sanitized operational errors")
def recent_errors(limit: int = Query(default=50, ge=1, le=100)) -> list[dict]:
    return metrics.recent_errors(limit=limit)


@router.get(
    "/metrics",
    response_class=PlainTextResponse,
    summary="Prometheus-compatible metrics export (admin only)",
)
def prometheus_metrics() -> str:
    return metrics.render_prometheus()


@router.get("/incidents", summary="List operational incidents")
def list_incidents() -> list[dict]:
    return incident_store.list_all()


@router.post("/incidents", status_code=status.HTTP_201_CREATED, summary="Create an incident")
def create_incident(
    payload: IncidentCreateRequest,
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    return incident_store.create(
        title=payload.title,
        severity=payload.severity,
        affected_service=payload.affected_service,
        description=payload.description,
        assigned_operator=payload.assigned_operator or current.user.email,
    )


@router.patch("/incidents/{incident_id}", summary="Update an incident")
def update_incident(incident_id: str, payload: IncidentUpdateRequest) -> dict:
    updated = incident_store.update(
        incident_id,
        status=payload.status,
        assigned_operator=payload.assigned_operator,
        resolution_notes=payload.resolution_notes,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return updated
