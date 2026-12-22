"""Tests for multi-registry provenance, change history, and freshness exposure."""

from __future__ import annotations

from app.models.enums import FreshnessStatus
from app.models.trial import Trial
from app.models.trial_intelligence import TrialChangeHistory, TrialSource
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.services.normalizer import normalize_clinicaltrials_gov_study
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, clone_study

ADMIN_HEADERS = {"X-Admin-API-Key": "test-secret-admin-key"}


def _upsert_clinicaltrials(db_session: Session, study: dict) -> Trial:
    repo = TrialRepository(db_session)
    trial, _ = repo.upsert(normalize_clinicaltrials_gov_study(study))
    db_session.commit()
    return trial


def test_upsert_creates_trial_source_provenance_row(db_session: Session) -> None:
    trial = _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))

    sources = list(
        db_session.execute(select(TrialSource).where(TrialSource.trial_id == trial.id))
        .scalars()
        .all()
    )
    assert len(sources) == 1
    assert sources[0].registry_code == "clinicaltrials_gov"
    assert sources[0].registry_id == "NCT00000001"
    assert sources[0].is_primary is True
    assert sources[0].source_last_updated_date is not None


def test_repeated_upsert_does_not_duplicate_source_rows(db_session: Session) -> None:
    _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))
    _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))
    _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))

    sources = list(db_session.execute(select(TrialSource)).scalars().all())
    assert len(sources) == 1

    trials = list(db_session.execute(select(Trial)).scalars().all())
    assert len(trials) == 1


def test_same_study_in_two_registries_is_linked_not_merged(db_session: Session) -> None:
    base = normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1))
    _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))

    ctri_variant = base.model_copy(
        update={
            "registry_source": "ctri",
            "registry_id": "CTRI/2026/01/000001",
            "registry_url": "https://ctri.nic.in/Clinicaltrials/pmaindet2.php?trialid=1",
        }
    )
    repo = TrialRepository(db_session)
    repo.upsert(ctri_variant)
    db_session.commit()

    trials = list(db_session.execute(select(Trial)).scalars().all())
    assert len(trials) == 2

    sources = list(db_session.execute(select(TrialSource)).scalars().all())
    assert len(sources) == 2
    assert {(s.registry_code, s.registry_id) for s in sources} == {
        ("clinicaltrials_gov", "NCT00000001"),
        ("ctri", "CTRI/2026/01/000001"),
    }


def test_field_change_writes_change_history_and_updates_ingestion_timestamp(
    db_session: Session,
) -> None:
    trial = _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))
    first_ingested_at = trial.last_ingested_at

    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["identificationModule"]["officialTitle"] = "Revised Mock Title"
    updated["protocolSection"]["statusModule"]["lastUpdatePostDateStruct"] = {
        "date": "2026-12-20",
        "type": "ACTUAL",
    }

    repo = TrialRepository(db_session)
    refreshed, action = repo.upsert(normalize_clinicaltrials_gov_study(updated))
    db_session.commit()

    assert action == "updated"
    assert refreshed.official_title == "Revised Mock Title"
    assert refreshed.last_ingested_at >= first_ingested_at

    history = list(
        db_session.execute(
            select(TrialChangeHistory).where(TrialChangeHistory.trial_id == trial.id)
        )
        .scalars()
        .all()
    )
    fields = {entry.field_name for entry in history}
    assert "title" in fields
    assert all(entry.change_type in {"added", "updated", "removed"} for entry in history)


def test_unchanged_record_writes_no_change_history(db_session: Session) -> None:
    trial = _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))
    repo = TrialRepository(db_session)
    _, action = repo.upsert(normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1)))
    db_session.commit()

    assert action == "unchanged"
    history = list(
        db_session.execute(
            select(TrialChangeHistory).where(TrialChangeHistory.trial_id == trial.id)
        )
        .scalars()
        .all()
    )
    assert history == []


def test_trial_detail_exposes_freshness_sources_and_ingestion(
    client: TestClient, db_session: Session
) -> None:
    RegistrySyncRepository(db_session).ensure_default_registries()
    _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))

    response = client.get("/api/v1/trials/NCT00000001")
    assert response.status_code == 200
    detail = response.json()

    assert detail["last_ingested_at"]
    assert len(detail["sources"]) == 1
    assert detail["sources"][0]["registry_code"] == "clinicaltrials_gov"

    freshness = detail["freshness"]
    assert freshness["status"] in {status.value for status in FreshnessStatus}
    assert freshness["data_source"] == "clinicaltrials_gov"
    assert freshness["source_url"] == detail["registry_url"]
    assert freshness["last_checked_at"]
    assert freshness["last_successful_ingestion_at"]


def test_trial_list_includes_freshness(client: TestClient, db_session: Session) -> None:
    RegistrySyncRepository(db_session).ensure_default_registries()
    _upsert_clinicaltrials(db_session, clone_study(SAMPLE_STUDY_1))

    response = client.get("/api/v1/trials?page=1&page_size=10")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["freshness"] is not None
    assert items[0]["freshness"]["data_source"] == "clinicaltrials_gov"
