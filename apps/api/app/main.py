"""TrialBridge FastAPI application entrypoint."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.core.error_tracking import capture_exception, init_error_tracking
from app.core.logging import configure_logging
from app.core.middleware import SecurityMiddleware
from app.services.bm25_index_service import BM25IndexService
from app.services.sync_scheduler import SyncScheduler

logger = logging.getLogger(__name__)


def _warm_bm25_index(settings: Settings) -> None:
    """Safely rebuild the in-memory BM25 index from PostgreSQL on startup.

    Never fails startup if the database is temporarily unavailable and never
    mutates authoritative registry records or bypasses admin authentication.
    """
    if not (settings.hybrid_search_enabled and settings.bm25_enabled):
        return
    session = get_session_factory()()
    try:
        service = BM25IndexService.from_settings(session, settings)
        if service.index.count() == 0:
            stats = service.rebuild()
            logger.info(
                "Startup BM25 recovery complete: trials=%d documents=%d",
                stats.trials_indexed,
                stats.documents_indexed,
            )
    except Exception:
        logger.warning(
            "Startup BM25 warmup skipped; index will rebuild lazily on first search.",
            exc_info=True,
        )
    finally:
        session.close()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    configure_logging(
        settings.log_level,
        service="trialbridge-api",
        environment=settings.app_env,
        json_format=settings.log_json_format,
    )
    init_error_tracking(
        provider=settings.error_tracking_provider,
        dsn=settings.sentry_dsn,
        environment=settings.app_env,
        release=settings.git_commit_sha or settings.app_version,
        traces_sample_rate=settings.sentry_traces_sample_rate,
    )
    _warm_bm25_index(settings)
    scheduler = SyncScheduler(settings)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown()


def create_app() -> FastAPI:
    """Create and configure the TrialBridge FastAPI instance."""
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "TrialBridge backend API for aggregating, normalizing, and discovering "
            "public clinical trial records from Indian and international registries. "
            "Hospital-level participant availability remains UNVERIFIED unless "
            "confirmed through an authorised source."
        ),
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(SecurityMiddleware, settings=settings)

    if settings.cors_origins:
        allowed_origins = (
            [origin for origin in settings.cors_origins if origin != "*"]
            if settings.is_deployed
            else settings.cors_origins
        )
        if allowed_origins:
            application.add_middleware(
                CORSMiddleware,
                allow_origins=allowed_origins,
                allow_credentials=True,
                allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                allow_headers=[
                    "Authorization",
                    "Content-Type",
                    "Accept",
                    "X-CSRF-Token",
                    "X-Admin-API-Key",
                    "X-Patient-API-Key",
                ],
            )

    @application.exception_handler(Exception)
    async def _safe_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        capture_exception(exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    application.include_router(health_router)
    application.include_router(api_v1_router)
    return application


app = create_app()
