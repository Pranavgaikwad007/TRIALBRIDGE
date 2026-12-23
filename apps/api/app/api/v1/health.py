"""Health check endpoints.

Three probes are exposed:

GET /health        — full health (backward-compatible): checks the API and database.
GET /health/live   — liveness probe: confirms the process is alive.
GET /health/ready  — readiness probe: confirms every required dependency is reachable.

All endpoints MUST NOT expose secrets, credentials, or patient data.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.common import HealthResponse, LivenessResponse, ReadinessResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


# ---------------------------------------------------------------------------
# Full health (backward-compatible)
# ---------------------------------------------------------------------------

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Full service and dependency health check",
)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Verify API availability and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        logger.exception("Database health check failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed.",
        ) from None

    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database=db_status,
    )


# ---------------------------------------------------------------------------
# Liveness probe — used by Docker HEALTHCHECK and Kubernetes liveness probe.
# Should only fail if the process itself is broken (import errors, deadlock).
# Does NOT check external dependencies.
# ---------------------------------------------------------------------------

@router.get(
    "/health/live",
    response_model=LivenessResponse,
    summary="Liveness probe",
)
def health_live(
    settings: Settings = Depends(get_settings),
) -> LivenessResponse:
    """Return 200 if the application process is alive."""
    return LivenessResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
    )


# ---------------------------------------------------------------------------
# Readiness probe — used by load balancers and orchestrators to decide whether
# to send traffic to this instance.  Checks all required dependencies.
# ---------------------------------------------------------------------------

@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
)
def health_ready(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReadinessResponse:
    """Return 200 when all required dependencies are reachable."""
    checks: dict[str, str] = {}
    overall_ok = True

    # Database check.
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        logger.exception("Readiness: database check failed")
        checks["database"] = "error"
        overall_ok = False

    # Optional Redis check (required when distributed rate limiting is enabled).
    if settings.rate_limit_enabled and settings.rate_limit_backend == "redis":
        if not settings.redis_url:
            checks["redis"] = "error"
            overall_ok = False
        else:
            try:
                import redis  # type: ignore[import-not-found]

                client = redis.Redis.from_url(
                    settings.redis_url, socket_connect_timeout=2, socket_timeout=2
                )
                client.ping()
                checks["redis"] = "ok"
            except Exception:
                logger.exception("Readiness: redis check failed")
                checks["redis"] = "error"
                overall_ok = False
    else:
        checks["redis"] = f"skipped ({settings.rate_limit_backend})"

    # Optional vector store check (only required when ChromaDB is explicitly configured).
    if settings.semantic_search_enabled and settings.vector_store_provider == "chroma":
        try:
            from app.api.deps import get_vector_store

            store = get_vector_store(settings)
            _ = store.count()
            checks["vector_store"] = "ok"
        except Exception:
            logger.exception("Readiness: vector store check failed")
            checks["vector_store"] = "error"
            overall_ok = False
    else:
        checks["vector_store"] = f"skipped ({settings.vector_store_provider})"

    if not overall_ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "checks": checks},
        )

    return ReadinessResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        checks=checks,
    )
