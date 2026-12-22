"""Orchestrates registry fetching, validation, normalization, and idempotent persistence."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.integrations.registries.base import BaseRegistryConnector, RegistrySearchParams
from app.integrations.registries.exceptions import RegistryAPIError
from app.models.enums import RegistryCode, SyncRunStatus, SyncTrigger
from app.models.registry_sync import SyncRun
from app.models.trial import Trial
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.services.normalizer import TrialNormalizationError, normalize_clinicaltrials_gov_study

logger = logging.getLogger(__name__)


def _safe_registry_id(raw_study: Any) -> str | None:
    if not isinstance(raw_study, dict):
        return None
    protocol = raw_study.get("protocolSection")
    if not isinstance(protocol, dict):
        return None
    ident = protocol.get("identificationModule")
    if not isinstance(ident, dict):
        return None
    nct_id = ident.get("nctId")
    return nct_id.strip().upper() if isinstance(nct_id, str) and nct_id.strip() else None


class IngestionService:
    """Runs idempotent clinical trial synchronization jobs against a registry connector."""

    def __init__(self, session: Session, connector: BaseRegistryConnector) -> None:
        self.session = session
        self.connector = connector
        self.trial_repo = TrialRepository(session)
        self.sync_repo = RegistrySyncRepository(session)

    def _normalize_study(self, raw_study: dict[str, Any]) -> Any:
        if self.connector.registry_code == RegistryCode.CLINICALTRIALS_GOV.value:
            return normalize_clinicaltrials_gov_study(raw_study)
        raise NotImplementedError(
            f"No normalizer registered for registry '{self.connector.registry_code}'."
        )

    @staticmethod
    def _notify_change(hook: Callable[[Trial], None], trial: Trial) -> None:
        """Invoke a post-persistence hook, isolating failures from ingestion."""
        try:
            hook(trial)
        except Exception:  # pragma: no cover - defensive: hooks must never break sync
            logger.exception(
                "Post-persistence hook failed for trial %s; ingestion is unaffected.", trial.id
            )

    def sync(
        self,
        params: RegistrySearchParams,
        *,
        max_studies: int = 50,
        max_pages: int = 5,
        trigger: SyncTrigger = SyncTrigger.MANUAL,
        on_trial_changed: Callable[[Trial], None] | None = None,
    ) -> SyncRun:
        """Fetch, validate, normalize, and upsert trials matching search parameters.

        ``on_trial_changed`` is an optional hook invoked after a trial is inserted
        or updated (never for unchanged records). It lets a higher orchestration
        layer trigger derived work such as semantic indexing without coupling the
        ingestion service to the vector store.
        """
        query_metadata = {
            "condition": params.condition,
            "statuses": [s.value for s in params.statuses],
            "country": params.country,
            "location": params.location,
            "query_term": params.query_term,
            "updated_since": params.updated_since.isoformat() if params.updated_since else None,
            "sort": params.sort,
            "page_size": params.page_size,
            "max_studies": max_studies,
            "max_pages": max_pages,
            "trigger": trigger.value,
        }
        run = self.sync_repo.start_run(
            self.connector.registry_code, query_metadata, trigger=trigger
        )
        run_id = run.id
        self.session.commit()

        logger.info(
            "Starting sync run %s for %s (condition=%r, country=%r, max_studies=%d)",
            run_id,
            self.connector.registry_code,
            params.condition,
            params.country,
            max_studies,
        )

        fetched_count = 0
        inserted_count = 0
        updated_count = 0
        unchanged_count = 0
        failed_count = 0
        pages_fetched = 0

        try:
            for page in self.connector.iter_studies(
                params, max_studies=max_studies, max_pages=max_pages
            ):
                pages_fetched += 1
                for raw_study in page.studies:
                    fetched_count += 1
                    candidate_id = _safe_registry_id(raw_study)
                    try:
                        normalized = self._normalize_study(raw_study)
                        trial, action = self.trial_repo.upsert(normalized, sync_run_id=run_id)
                        if action == "inserted":
                            inserted_count += 1
                        elif action == "updated":
                            updated_count += 1
                        else:
                            unchanged_count += 1
                        self.session.commit()
                        if on_trial_changed is not None and action in ("inserted", "updated"):
                            self._notify_change(on_trial_changed, trial)
                    except TrialNormalizationError as exc:
                        self.session.rollback()
                        failed_count += 1
                        self.sync_repo.record_failure(
                            run_id,
                            registry_id=candidate_id,
                            stage="normalization",
                            error_type=type(exc).__name__,
                            error_message=str(exc),
                            raw_excerpt={"keys": list(raw_study.keys())}
                            if isinstance(raw_study, dict)
                            else None,
                        )
                        self.session.commit()
                        logger.warning(
                            "Normalization failed in run %s (id=%s): %s",
                            run_id,
                            candidate_id,
                            exc,
                        )
                    except Exception as exc:  # pragma: no cover - defensive persistence guard
                        self.session.rollback()
                        failed_count += 1
                        self.sync_repo.record_failure(
                            run_id,
                            registry_id=candidate_id,
                            stage="persistence",
                            error_type=type(exc).__name__,
                            error_message=str(exc),
                        )
                        self.session.commit()
                        logger.exception(
                            "Unexpected error persisting trial in run %s (id=%s)",
                            run_id,
                            candidate_id,
                        )

            run = self.session.get(SyncRun, run_id)
            assert run is not None
            run.fetched_count = fetched_count
            run.inserted_count = inserted_count
            run.updated_count = updated_count
            run.unchanged_count = unchanged_count
            run.failed_count = failed_count
            run.pages_fetched = pages_fetched

            final_status = (
                SyncRunStatus.COMPLETED_WITH_ERRORS
                if failed_count > 0
                else SyncRunStatus.COMPLETED
            )
            error_summary = (
                f"{failed_count} study record(s) failed normalization or persistence."
                if failed_count > 0
                else None
            )
            self.sync_repo.complete_run(run, status=final_status, error_message=error_summary)
            self.session.commit()
            logger.info(
                "Completed sync run %s: status=%s fetched=%d inserted=%d updated=%d "
                "unchanged=%d failed=%d",
                run.id,
                run.status,
                run.fetched_count,
                run.inserted_count,
                run.updated_count,
                run.unchanged_count,
                run.failed_count,
            )
            return run

        except RegistryAPIError as exc:
            self.session.rollback()
            run = self.session.get(SyncRun, run_id)
            assert run is not None
            run.fetched_count = fetched_count
            run.inserted_count = inserted_count
            run.updated_count = updated_count
            run.unchanged_count = unchanged_count
            run.failed_count = failed_count
            run.pages_fetched = pages_fetched
            self.sync_repo.record_failure(
                run_id,
                registry_id=None,
                stage="fetch",
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
            self.sync_repo.complete_run(run, status=SyncRunStatus.FAILED, error_message=str(exc))
            self.session.commit()
            logger.error("Sync run %s failed due to registry error: %s", run_id, exc)
            return run
