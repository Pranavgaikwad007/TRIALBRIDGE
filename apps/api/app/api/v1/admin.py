"""Protected administrative synchronization endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_clinicaltrials_connector
from app.core.database import get_db
from app.core.security import require_admin_access
from app.integrations.registries.base import RegistrySearchParams
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.schemas.sync import ClinicalTrialsSyncRequest, SyncRunResponse
from app.services.ingestion_service import IngestionService

router = APIRouter(
    prefix="/admin/sync",
    tags=["admin"],
    dependencies=[Depends(require_admin_access)],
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

    Requires `X-Admin-API-Key` header matching `ADMIN_API_KEY` (or explicit
    `ADMIN_ALLOW_DEV_OPEN=true` while `APP_ENV=development`).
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
    return SyncRunResponse(
        sync_run_id=run.id,
        registry_code=run.registry_code,
        status=run.status,
        started_at=run.started_at,
        completed_at=run.completed_at,
        fetched_count=run.fetched_count,
        inserted_count=run.inserted_count,
        updated_count=run.updated_count,
        unchanged_count=run.unchanged_count,
        failed_count=run.failed_count,
        pages_fetched=run.pages_fetched,
        error_message=run.error_message,
    )
