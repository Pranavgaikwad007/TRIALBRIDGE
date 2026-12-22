"""Application service for querying trials and registry status."""

from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.base import utc_now
from app.models.enums import SyncRunStatus
from app.models.registry_sync import RegistrySource
from app.models.trial import Trial
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.common import PaginatedResponse
from app.schemas.registry import RegistryStatusResponse, SyncRunSummary
from app.schemas.trial import (
    TrialDetailResponse,
    TrialFreshnessResponse,
    TrialSummaryResponse,
)
from app.services.freshness_service import FRESHNESS_EXPLANATIONS, classify_trial_freshness


def _to_summary(trial: Trial, freshness: TrialFreshnessResponse) -> TrialSummaryResponse:
    countries = sorted({loc.country for loc in trial.locations if loc.country})
    return TrialSummaryResponse(
        id=trial.id,
        registry_source=trial.registry_source,
        registry_id=trial.registry_id,
        official_title=trial.official_title,
        brief_title=trial.brief_title,
        brief_summary=trial.brief_summary,
        conditions=trial.conditions,
        study_type=trial.study_type,
        study_phase=trial.study_phase,
        phases=trial.phases,
        recruitment_status=trial.recruitment_status,
        raw_status=trial.raw_status,
        countries=countries,
        location_count=len(trial.locations),
        start_date_raw=trial.start_date_raw,
        completion_date_raw=trial.completion_date_raw,
        registry_last_updated_raw=trial.registry_last_updated_raw,
        last_fetched_at=trial.last_fetched_at,
        registry_url=trial.registry_url,
        freshness=freshness,
    )


class TrialService:
    """Read-side service translating ORM models to API response schemas."""

    def __init__(self, session: Session, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.trial_repo = TrialRepository(session)
        self.sync_repo = RegistrySyncRepository(session)
        self._source_available_cache: dict[str, bool] = {}

    def _source_available(self, registry_code: str) -> bool:
        """Whether the trial's source registry was reachable during its last sync."""
        cached = self._source_available_cache.get(registry_code)
        if cached is not None:
            return cached
        source = self.session.get(RegistrySource, registry_code)
        available = True
        if source is not None:
            latest = self.sync_repo.get_latest_run(registry_code)
            if not source.is_enabled:
                available = False
            elif latest is not None and latest.status == SyncRunStatus.FAILED.value:
                available = False
        self._source_available_cache[registry_code] = available
        return available

    def _freshness_for(self, trial: Trial) -> TrialFreshnessResponse:
        source_available = self._source_available(trial.registry_source)
        status = classify_trial_freshness(
            trial,
            now=utc_now(),
            source_available=source_available,
            fresh_days=self.settings.freshness_fresh_days,
            revalidation_days=self.settings.freshness_revalidation_days,
        )
        return TrialFreshnessResponse(
            status=status,
            explanation=FRESHNESS_EXPLANATIONS[status],
            registry_last_updated_date=trial.registry_last_updated_date,
            registry_last_updated_raw=trial.registry_last_updated_raw,
            last_checked_at=trial.last_fetched_at,
            last_successful_ingestion_at=trial.last_ingested_at,
            data_source=trial.registry_source,
            source_url=trial.registry_url,
            source_available=source_available,
        )

    def freshness_for(self, trial: Trial) -> TrialFreshnessResponse:
        """Public accessor for a trial's internal data-freshness classification."""
        return self._freshness_for(trial)

    def list_trials(
        self,
        *,
        query: str | None = None,
        status: str | None = None,
        country: str | None = None,
        city: str | None = None,
        condition: str | None = None,
        phase: str | None = None,
        study_type: str | None = None,
        registry_source: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[TrialSummaryResponse]:
        trials, total = self.trial_repo.list_trials(
            query=query,
            status=status,
            country=country,
            city=city,
            condition=condition,
            phase=phase,
            study_type=study_type,
            registry_source=registry_source,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PaginatedResponse(
            items=[_to_summary(trial, self._freshness_for(trial)) for trial in trials],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_trial(
        self, registry_id: str, *, registry_source: str | None = None
    ) -> TrialDetailResponse | None:
        trial = self.trial_repo.get_by_registry_id(
            registry_id,
            registry_source=registry_source,
            include_relations=True,
        )
        if trial is None:
            return None
        detail = TrialDetailResponse.model_validate(trial)
        detail.freshness = self._freshness_for(trial)
        return detail

    def get_registry_statuses(self) -> list[RegistryStatusResponse]:
        sources = self.sync_repo.list_registries()
        counts = self.trial_repo.count_by_registry()
        results: list[RegistryStatusResponse] = []
        for source in sources:
            latest = self.sync_repo.get_latest_run(source.code)
            results.append(
                RegistryStatusResponse(
                    code=source.code,
                    display_name=source.display_name,
                    base_url=source.base_url,
                    integration_status=source.integration_status,
                    is_enabled=source.is_enabled,
                    notes=source.notes,
                    trial_count=counts.get(source.code, 0),
                    last_successful_sync_at=source.last_successful_sync_at,
                    last_sync_attempt_at=source.last_sync_attempt_at,
                    last_error_message=source.last_error_message,
                    latest_run=SyncRunSummary.model_validate(latest) if latest else None,
                )
            )
        return results
