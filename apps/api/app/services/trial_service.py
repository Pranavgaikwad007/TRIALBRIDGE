"""Application service for querying trials and registry status."""

from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.models.trial import Trial
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.common import PaginatedResponse
from app.schemas.registry import RegistryStatusResponse, SyncRunSummary
from app.schemas.trial import TrialDetailResponse, TrialSummaryResponse


def _to_summary(trial: Trial) -> TrialSummaryResponse:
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
    )


class TrialService:
    """Read-side service translating ORM models to API response schemas."""

    def __init__(self, session: Session) -> None:
        self.trial_repo = TrialRepository(session)
        self.sync_repo = RegistrySyncRepository(session)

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
            items=[_to_summary(trial) for trial in trials],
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
        return TrialDetailResponse.model_validate(trial)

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
