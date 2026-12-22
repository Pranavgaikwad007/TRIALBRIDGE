"""Tests for ingestion synchronization, deduplication, updates, and failure logging."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.integrations.registries.base import (
    BaseRegistryConnector,
    RegistrySearchPage,
    RegistrySearchParams,
)
from app.integrations.registries.exceptions import RegistryAPIError
from app.models.enums import (
    HospitalAvailabilityStatus,
    RecruitmentStatus,
    RegistryCode,
    RegistryIntegrationStatus,
    SyncRunStatus,
)
from app.models.registry_sync import RegistrySource, SyncFailure
from app.models.trial import Trial, TrialStatusHistory
from app.services.ingestion_service import IngestionService
from sqlalchemy import select
from sqlalchemy.orm import Session

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, SAMPLE_STUDY_2, clone_study


class FakeRegistryConnector(BaseRegistryConnector):
    registry_code = RegistryCode.CLINICALTRIALS_GOV.value
    display_name = "ClinicalTrials.gov (Fake)"
    base_url = "https://clinicaltrials.gov/api/v2"
    integration_status = RegistryIntegrationStatus.ACTIVE

    def __init__(self, pages: list[RegistrySearchPage] | None = None, error: Exception | None = None) -> None:
        self._pages = pages or []
        self._error = error

    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        if self._error is not None:
            raise self._error
        if not self._pages:
            return RegistrySearchPage(studies=[])
        return self._pages.pop(0)

    def get_study(self, registry_id: str) -> dict[str, Any]:
        raise NotImplementedError


def test_insert_unchanged_update_and_status_history(db_session: Session) -> None:
    # 1. Initial sync inserts 2 unique records (duplicate in same page deduplicated).
    first_connector = FakeRegistryConnector(
        pages=[
            RegistrySearchPage(
                studies=[clone_study(SAMPLE_STUDY_1), clone_study(SAMPLE_STUDY_1)],
                next_page_token="p2",
            ),
            RegistrySearchPage(studies=[clone_study(SAMPLE_STUDY_2)]),
        ]
    )
    run1 = IngestionService(db_session, first_connector).sync(
        RegistrySearchParams(condition="cancer", page_size=2),
        max_studies=10,
        max_pages=5,
    )
    assert run1.status == SyncRunStatus.COMPLETED.value
    assert run1.fetched_count == 3
    assert run1.inserted_count == 2
    assert run1.unchanged_count == 1
    assert run1.failed_count == 0
    assert run1.pages_fetched == 2

    trials = list(db_session.execute(select(Trial)).scalars().all())
    assert len(trials) == 2

    # Simulate an authorised verification on Mumbai site to ensure sync preserves it.
    study1 = db_session.execute(
        select(Trial).where(Trial.registry_id == "NCT00000001")
    ).scalar_one()
    mumbai = next(loc for loc in study1.locations if loc.city == "Mumbai")
    mumbai.hospital_availability_status = HospitalAvailabilityStatus.CONFIRMED_OPEN.value
    mumbai.availability_verified_at = datetime.now(UTC)
    db_session.commit()

    # 2. Re-sync unchanged study -> unchanged count increments, no new history entry.
    second_connector = FakeRegistryConnector(
        pages=[RegistrySearchPage(studies=[clone_study(SAMPLE_STUDY_1)])]
    )
    run2 = IngestionService(db_session, second_connector).sync(RegistrySearchParams())
    assert run2.unchanged_count == 1
    assert run2.updated_count == 0

    # 3. Registry status changes from RECRUITING -> SUSPENDED -> triggers update + history entry.
    updated_study = clone_study(SAMPLE_STUDY_1)
    updated_study["protocolSection"]["statusModule"]["overallStatus"] = "SUSPENDED"
    updated_study["protocolSection"]["statusModule"]["lastUpdatePostDateStruct"] = {
        "date": "2026-12-01",
        "type": "ACTUAL",
    }
    third_connector = FakeRegistryConnector(
        pages=[RegistrySearchPage(studies=[updated_study])]
    )
    run3 = IngestionService(db_session, third_connector).sync(RegistrySearchParams())
    assert run3.updated_count == 1

    db_session.expire_all()
    refreshed = db_session.execute(
        select(Trial).where(Trial.registry_id == "NCT00000001")
    ).scalar_one()
    assert refreshed.recruitment_status == RecruitmentStatus.SUSPENDED.value

    mumbai_after = next(loc for loc in refreshed.locations if loc.city == "Mumbai")
    boston_after = next(loc for loc in refreshed.locations if loc.city == "Boston")
    assert mumbai_after.hospital_availability_status == (
        HospitalAvailabilityStatus.CONFIRMED_OPEN.value
    )
    assert boston_after.hospital_availability_status == (
        HospitalAvailabilityStatus.UNVERIFIED.value
    )

    history = list(
        db_session.execute(
            select(TrialStatusHistory)
            .where(TrialStatusHistory.trial_id == refreshed.id)
            .order_by(TrialStatusHistory.changed_at.asc())
        )
        .scalars()
        .all()
    )
    assert len(history) == 2
    assert history[0].previous_status is None
    assert history[0].new_status == RecruitmentStatus.RECRUITING.value
    assert history[1].previous_status == RecruitmentStatus.RECRUITING.value
    assert history[1].new_status == RecruitmentStatus.SUSPENDED.value

    source = db_session.get(RegistrySource, RegistryCode.CLINICALTRIALS_GOV.value)
    assert source is not None
    assert source.last_successful_sync_at is not None


def test_malformed_record_recorded_in_sync_failures(db_session: Session) -> None:
    connector = FakeRegistryConnector(
        pages=[
            RegistrySearchPage(
                studies=[
                    {"protocolSection": {"identificationModule": {}}},  # missing nctId
                    clone_study(SAMPLE_STUDY_1),
                ]
            )
        ]
    )
    run = IngestionService(db_session, connector).sync(RegistrySearchParams())
    assert run.status == SyncRunStatus.COMPLETED_WITH_ERRORS.value
    assert run.inserted_count == 1
    assert run.failed_count == 1

    failures = list(
        db_session.execute(select(SyncFailure).where(SyncFailure.sync_run_id == run.id))
        .scalars()
        .all()
    )
    assert len(failures) == 1
    assert failures[0].stage == "normalization"


def test_registry_fetch_failure_marks_run_failed(db_session: Session) -> None:
    connector = FakeRegistryConnector(
        error=RegistryAPIError("upstream failure", registry_code="clinicaltrials_gov")
    )
    run = IngestionService(db_session, connector).sync(RegistrySearchParams())
    assert run.status == SyncRunStatus.FAILED.value
    assert "upstream failure" in (run.error_message or "")

    source = db_session.get(RegistrySource, RegistryCode.CLINICALTRIALS_GOV.value)
    assert source is not None
    assert source.last_successful_sync_at is None
    assert source.last_error_message is not None
