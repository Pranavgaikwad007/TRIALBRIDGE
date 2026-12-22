"""Protected administrative synchronization endpoints.

Every route on this router is guarded by ``require_admin_access`` so that
administrative synchronization operations are never exposed publicly.
"""

from __future__ import annotations

from dataclasses import replace

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_clinicaltrials_connector
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_admin_access
from app.integrations.registries.base import RegistrySearchParams
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.integrations.registries.exceptions import RegistryAPIError
from app.models.enums import SyncTrigger
from app.schemas.sync import (
    ClinicalTrialsSyncRequest,
    SyncErrorListResponse,
    SyncHistoryResponse,
    SyncRunRequest,
    SyncRunResponse,
    SyncStatusResponse,
)
from app.services import sync_service
from app.services.ingestion_service import IngestionService

router = APIRouter(
    prefix="/admin/sync",
    tags=["admin"],
    dependencies=[Depends(require_admin_access)],
)


def _run_response(run: object) -> SyncRunResponse:
    """Adapt a persisted SyncRun into the compact run response schema."""
    return SyncRunResponse(
        sync_run_id=run.id,  # type: ignore[attr-defined]
        registry_code=run.registry_code,  # type: ignore[attr-defined]
        status=run.status,  # type: ignore[attr-defined]
        trigger=run.trigger,  # type: ignore[attr-defined]
        started_at=run.started_at,  # type: ignore[attr-defined]
        completed_at=run.completed_at,  # type: ignore[attr-defined]
        fetched_count=run.fetched_count,  # type: ignore[attr-defined]
        inserted_count=run.inserted_count,  # type: ignore[attr-defined]
        updated_count=run.updated_count,  # type: ignore[attr-defined]
        unchanged_count=run.unchanged_count,  # type: ignore[attr-defined]
        failed_count=run.failed_count,  # type: ignore[attr-defined]
        pages_fetched=run.pages_fetched,  # type: ignore[attr-defined]
        error_message=run.error_message,  # type: ignore[attr-defined]
    )


@router.post(
    "/clinicaltrials",
    response_model=SyncRunResponse,
    summary="Trigger ClinicalTrials.gov API v2 synchronization",
)
def sync_clinicaltrials_gov(
    payload: ClinicalTrialsSyncRequest,
    db: Session = Depends(get_db),
    connector: ClinicalTrialsGovConnector = Depends(get_clinicaltrials_connector),
) -> SyncRunResponse:
    """Fetch, normalize, and upsert clinical trials from ClinicalTrials.gov API v2.

    This is the Phase 01 direct-connector route retained for backward
    compatibility. Prefer ``POST /admin/sync/run`` for the adapter-driven,
    watermark-aware orchestration path.
    """
    search_params = RegistrySearchParams(
        condition=payload.condition,
        statuses=tuple(payload.statuses),
        country=payload.country,
        location=payload.location,
        query_term=payload.query_term,
        page_size=payload.page_size,
        count_total=True,
    )
    service = IngestionService(db, connector)
    run = service.sync(
        search_params,
        max_studies=payload.max_studies,
        max_pages=payload.max_pages,
    )
    return _run_response(run)


@router.get(
    "/status",
    response_model=SyncStatusResponse,
    summary="Synchronization status across registries",
)
def get_sync_status(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SyncStatusResponse:
    """Return per-registry sync health, watermarks, and declared capabilities."""
    return sync_service.get_sync_status(db, settings=settings)


@router.get(
    "/history",
    response_model=SyncHistoryResponse,
    summary="Recent synchronization run history",
)
def get_sync_history(
    db: Session = Depends(get_db),
    registry_code: str | None = Query(default=None, max_length=50),
    limit: int = Query(default=20, ge=1, le=200),
) -> SyncHistoryResponse:
    """Return the most recent synchronization runs, newest first."""
    return sync_service.get_sync_history(
        db, registry_code=registry_code, limit=limit
    )


@router.get(
    "/errors",
    response_model=SyncErrorListResponse,
    summary="Recent synchronization failures",
)
def get_sync_errors(
    db: Session = Depends(get_db),
    registry_code: str | None = Query(default=None, max_length=50),
    limit: int = Query(default=50, ge=1, le=500),
) -> SyncErrorListResponse:
    """Return recent ingestion/normalization failures for troubleshooting."""
    return sync_service.get_sync_errors(
        db, registry_code=registry_code, limit=limit
    )


@router.post(
    "/run",
    response_model=SyncRunResponse,
    summary="Run a synchronization for a registry (adapter-driven)",
)
def run_sync(
    payload: SyncRunRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SyncRunResponse:
    """Execute an on-demand synchronization using the registry adapter factory.

    When ``incremental`` is true and no explicit ``updated_since`` is supplied,
    the registry's last-successful-sync watermark (minus a safety overlap) is
    applied. Registries without authorised automated access are recorded as a
    FAILED run rather than raising, so monitoring stays observable.
    """
    explicit_filters = any(
        (payload.condition, payload.statuses, payload.country, payload.location, payload.query_term)
    )
    if not payload.incremental and not explicit_filters and payload.updated_since is None:
        # Full sync with no window: bypass the watermark entirely.
        search_params: RegistrySearchParams | None = RegistrySearchParams(
            page_size=payload.page_size or settings.sync_default_page_size,
            sort="LastUpdatePostDate:desc",
            count_total=True,
        )
    else:
        search_params = RegistrySearchParams(
            condition=payload.condition,
            statuses=tuple(payload.statuses),
            country=payload.country,
            location=payload.location,
            query_term=payload.query_term,
            page_size=payload.page_size or settings.sync_default_page_size,
            updated_since=payload.updated_since,
            sort="LastUpdatePostDate:desc",
            count_total=True,
        )
        if payload.incremental and payload.updated_since is None:
            watermark = sync_service.build_incremental_search_params(
                db, payload.registry_code, settings
            )
            search_params = replace(
                search_params, updated_since=watermark.updated_since, sort=watermark.sort
            )

    try:
        run = sync_service.run_registry_sync(
            db,
            payload.registry_code,
            settings=settings,
            trigger=SyncTrigger.MANUAL,
            params=search_params,
            max_studies=payload.max_studies,
            max_pages=payload.max_pages,
        )
    except RegistryAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return _run_response(run)


__all__ = [
    "get_sync_errors",
    "get_sync_history",
    "get_sync_status",
    "router",
    "run_sync",
    "sync_clinicaltrials_gov",
]
