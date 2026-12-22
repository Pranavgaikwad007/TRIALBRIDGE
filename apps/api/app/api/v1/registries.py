"""Registry status and synchronization monitoring endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.registry import RegistryStatusResponse
from app.services.trial_service import TrialService

router = APIRouter(prefix="/registries", tags=["registries"])


@router.get(
    "/status",
    response_model=list[RegistryStatusResponse],
    summary="Get operational and sync status of configured registries",
)
def get_registries_status(db: Session = Depends(get_db)) -> list[RegistryStatusResponse]:
    """Return registry integration readiness, trial counts, and latest sync telemetry."""
    service = TrialService(db)
    return service.get_registry_statuses()
