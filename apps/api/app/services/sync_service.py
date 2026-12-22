"""Orchestrates registry synchronization runs used by the scheduler, CLI, and admin API.

This service sits above :class:`IngestionService` and adds:
- Incremental watermarks derived from each registry's last successful sync.
- Run-level retries with exponential backoff on transient upstream failures.
- Clear, non-crashing handling of registries that are not yet authorised.
- Read models for administrative synchronization monitoring.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.registries.base import BaseRegistryConnector, RegistrySearchParams
from app.integrations.registries.registry import adapter_metadata, build_connector
from app.models.enums import SyncRunStatus, SyncTrigger
from app.models.registry_sync import RegistrySource, SyncRun
from app.models.semantic_index import SemanticIndexRun
from app.models.trial import Trial
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.sync import (
    RegistrySyncStatus,
    SyncErrorDetail,
    SyncErrorListResponse,
    SyncHistoryResponse,
    SyncRunDetail,
    SyncStatusResponse,
)
from app.services.bm25_index_service import BM25IndexService
from app.services.ingestion_service import IngestionService
from app.services.semantic_index_service import SemanticIndexService

logger = logging.getLogger(__name__)


def build_incremental_search_params(
    session: Session,
    registry_code: str,
    settings: Settings,
) -> RegistrySearchParams:
    """Build incremental search parameters from the registry's sync watermark.

    The watermark is the registry's last *successful* sync time (not the last
    attempt), minus a small safety overlap so records updated right around the
    previous run boundary are not missed. Results are sorted by the registry's
    last-updated date (newest first) so partial runs still capture the freshest
    records first.
    """
    updated_since = None
    source = session.get(RegistrySource, registry_code)
    if source is not None and source.last_successful_sync_at is not None:
        updated_since = (
            source.last_successful_sync_at.date()
            - timedelta(days=settings.clinicaltrials_incremental_overlap_days)
        )
    return RegistrySearchParams(
        page_size=settings.sync_default_page_size,
        updated_since=updated_since,
        sort="LastUpdatePostDate:desc",
        count_total=True,
    )


def _record_unsupported_run(
    session: Session,
    registry_code: str,
    connector_name: str,
    trigger: SyncTrigger,
    message: str,
) -> SyncRun:
    """Record a FAILED run for a registry that has no authorised automated access."""
    sync_repo = RegistrySyncRepository(session)
    run = sync_repo.start_run(
        registry_code,
        {"trigger": trigger.value, "supported": False},
        trigger=trigger,
    )
    sync_repo.record_failure(
        run.id,
        registry_id=None,
        stage="integration",
        error_type="RegistryIntegrationPending",
        error_message=message,
    )
    sync_repo.complete_run(run, status=SyncRunStatus.FAILED, error_message=message)
    session.commit()
    logger.warning("Sync for %s (%s) not run: %s", registry_code, connector_name, message)
    return run


def index_trials_after_sync(
    session: Session,
    trials: list[Trial],
    *,
    settings: Settings | None = None,
    trigger: SyncTrigger = SyncTrigger.SCHEDULED,
) -> SemanticIndexRun | None:
    """Semantically index a set of just-changed trials, tolerating failure.

    This is the modular bridge between registry synchronization and vector
    indexing: it never raises, so an embedding or vector-store problem cannot
    corrupt or abort registry ingestion. A failure is logged and recoverable by
    re-running indexing through the admin endpoint or CLI.
    """
    if not trials:
        return None
    settings = settings or get_settings()
    try:
        service = SemanticIndexService.from_settings(session, settings)
        return service.run_index(trials=trials, trigger=trigger, prune=False)
    except Exception:
        logger.exception(
            "Semantic indexing after sync failed; registry data is unaffected. "
            "Re-run indexing via the admin endpoint or the reindex CLI."
        )
        return None


def refresh_keyword_index_after_sync(
    session: Session,
    trials: list[Trial],
    *,
    settings: Settings | None = None,
) -> int:
    """Incrementally refresh the BM25 keyword index for just-changed trials.

    The keyword index is derived and dependency-free (no embeddings, no model
    download), so keeping it current after a sync is cheap. This is best-effort:
    it never raises, so a keyword-index problem cannot abort or corrupt registry
    ingestion. Trials that changed are upserted by stable document id, so the
    index never accumulates duplicate or obsolete keyword documents.
    """
    if not trials:
        return 0
    settings = settings or get_settings()
    if not settings.bm25_enabled:
        return 0
    try:
        service = BM25IndexService.from_settings(session, settings)
        return service.index_trials(trials)
    except Exception:
        logger.exception(
            "BM25 keyword indexing after sync failed; registry data is unaffected. "
            "Re-run indexing via the admin endpoint."
        )
        return 0


def run_registry_sync(
    session: Session,
    registry_code: str,
    *,
    settings: Settings | None = None,
    trigger: SyncTrigger = SyncTrigger.MANUAL,
    params: RegistrySearchParams | None = None,
    connector: BaseRegistryConnector | None = None,
    max_studies: int | None = None,
    max_pages: int | None = None,
    retry_attempts: int | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> SyncRun:
    """Run one synchronization for a registry, applying watermark and retries.

    Retries create a fresh :class:`SyncRun` per attempt so the full history is
    auditable. Registries without an authorised automated interface are recorded
    as a FAILED run with an explanatory message rather than raising, so the rest
    of the application keeps functioning. An explicit ``connector`` may be
    supplied for testing; otherwise one is built from the registry factory.
    """
    settings = settings or get_settings()
    owns_connector = connector is None
    if connector is None:
        connector = build_connector(registry_code, settings)
    try:
        if not connector.capabilities.search_studies:
            return _record_unsupported_run(
                session,
                registry_code,
                connector.display_name,
                trigger,
                (
                    f"{connector.display_name} does not expose an authorised automated "
                    "search interface; see docs/ctri-integration.md."
                ),
            )

        search_params = params or build_incremental_search_params(session, registry_code, settings)
        attempts = settings.sync_retry_attempts if retry_attempts is None else retry_attempts
        study_limit = max_studies if max_studies is not None else settings.sync_default_max_studies
        page_limit = max_pages if max_pages is not None else settings.sync_default_max_pages

        last_run: SyncRun | None = None
        changed_trials: list[Trial] = []

        def _collect(trial: Trial) -> None:
            changed_trials.append(trial)

        hook = _collect
        for attempt in range(attempts + 1):
            changed_trials.clear()
            last_run = IngestionService(session, connector).sync(
                search_params,
                max_studies=study_limit,
                max_pages=page_limit,
                trigger=trigger,
                on_trial_changed=hook,
            )
            if last_run.status != SyncRunStatus.FAILED.value:
                break
            if attempt < attempts:
                delay = settings.sync_retry_backoff_seconds * (2**attempt)
                logger.warning(
                    "Sync run %s for %s failed; retrying in %.1fs (attempt %d/%d)",
                    last_run.id,
                    registry_code,
                    delay,
                    attempt + 1,
                    attempts,
                )
                sleep_fn(delay)
        assert last_run is not None
        if changed_trials:
            refresh_keyword_index_after_sync(session, list(changed_trials), settings=settings)
        if settings.semantic_index_on_sync and changed_trials:
            index_trials_after_sync(session, list(changed_trials), settings=settings)
        return last_run
    finally:
        if owns_connector:
            close = getattr(connector, "close", None)
            if callable(close):
                close()


def send_failure_alert(run: SyncRun, settings: Settings) -> None:
    """POST a compact failure alert to the configured webhook, if any.

    Alert failures are logged and never raised — monitoring must not break sync.
    """
    webhook = settings.sync_alert_webhook_url
    if not webhook:
        return
    try:
        import httpx

        httpx.post(
            webhook,
            json={
                "event": "trialbridge.sync.failed",
                "registry_code": run.registry_code,
                "sync_run_id": run.id,
                "trigger": run.trigger,
                "status": run.status,
                "error_message": run.error_message,
                "failed_count": run.failed_count,
            },
            timeout=10.0,
        )
    except Exception:  # pragma: no cover - alerting must never break sync
        logger.exception("Failed to deliver sync failure alert for run %s", run.id)


def notify_if_failed(run: SyncRun, settings: Settings) -> None:
    """Send a failure alert when a run ended unsuccessfully."""
    if run.status == SyncRunStatus.FAILED.value:
        send_failure_alert(run, settings)


def describe_registry(registry_code: str) -> dict[str, Any]:
    """Return declared adapter metadata for a registry code (or an empty dict)."""
    return adapter_metadata(registry_code) or {}


def get_sync_status(session: Session, *, settings: Settings | None = None) -> SyncStatusResponse:
    """Build the administrative synchronization status snapshot."""
    settings = settings or get_settings()
    sync_repo = RegistrySyncRepository(session)
    trial_repo = TrialRepository(session)
    counts = trial_repo.count_by_registry()

    registries: list[RegistrySyncStatus] = []
    for source in sync_repo.list_registries():
        metadata = describe_registry(source.code)
        latest = sync_repo.get_latest_run(source.code)
        registries.append(
            RegistrySyncStatus(
                code=source.code,
                display_name=source.display_name,
                base_url=source.base_url,
                integration_status=source.integration_status,
                is_enabled=source.is_enabled,
                notes=source.notes,
                trial_count=counts.get(source.code, 0),
                capabilities=list(metadata.get("capabilities", [])),
                unsupported_operations=list(metadata.get("unsupported_operations", [])),
                limitations=metadata.get("limitations"),
                last_successful_sync_at=source.last_successful_sync_at,
                last_sync_attempt_at=source.last_sync_attempt_at,
                last_error_message=source.last_error_message,
                latest_run=SyncRunDetail.model_validate(latest) if latest else None,
            )
        )

    return SyncStatusResponse(
        scheduler_enabled=settings.sync_scheduler_enabled,
        scheduler_timezone=settings.sync_scheduler_timezone,
        schedules=dict(settings.sync_registry_schedules),
        registries=registries,
    )


def get_sync_history(
    session: Session, *, registry_code: str | None = None, limit: int = 20
) -> SyncHistoryResponse:
    """Return recent synchronization runs for administrative history views."""
    runs = RegistrySyncRepository(session).list_recent_runs(
        registry_code=registry_code, limit=limit
    )
    return SyncHistoryResponse(
        total=len(runs),
        runs=[SyncRunDetail.model_validate(run) for run in runs],
    )


def get_sync_errors(
    session: Session, *, registry_code: str | None = None, limit: int = 50
) -> SyncErrorListResponse:
    """Return recent synchronization failures for administrative troubleshooting."""
    failures = RegistrySyncRepository(session).list_recent_failures(
        registry_code=registry_code, limit=limit
    )
    errors: list[SyncErrorDetail] = []
    for failure in failures:
        detail = SyncErrorDetail.model_validate(failure)
        if failure.sync_run is not None:
            detail.registry_code = failure.sync_run.registry_code
        errors.append(detail)
    return SyncErrorListResponse(total=len(errors), errors=errors)


__all__ = [
    "build_incremental_search_params",
    "describe_registry",
    "get_sync_errors",
    "get_sync_history",
    "get_sync_status",
    "index_trials_after_sync",
    "notify_if_failed",
    "refresh_keyword_index_after_sync",
    "run_registry_sync",
    "send_failure_alert",
]
