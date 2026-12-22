"""Tests for field-level change detection between stored and incoming records."""

from __future__ import annotations

from app.models.trial import Trial
from app.repositories.trial_repository import TrialRepository
from app.services.change_detection import (
    TRACKED_FIELDS,
    detect_changes,
    diff_snapshots,
    snapshot_from_normalized,
)
from app.services.normalizer import normalize_clinicaltrials_gov_study
from sqlalchemy.orm import Session

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, clone_study


def _insert_original(db_session: Session) -> Trial:
    repo = TrialRepository(db_session)
    repo.upsert(normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1)))
    db_session.commit()
    db_session.expire_all()
    trial = repo.get_by_registry_id("NCT00000001", include_relations=True)
    assert trial is not None
    return trial


def _detect(trial: Trial, study: dict) -> list:
    return detect_changes(trial, normalize_clinicaltrials_gov_study(study))


def _changed_fields(changes: list) -> set[str]:
    return {change.field_name for change in changes}


def test_tracked_fields_cover_required_signal_set() -> None:
    assert set(TRACKED_FIELDS) == {
        "recruitment_status",
        "title",
        "eligibility_criteria",
        "study_locations",
        "hospital_information",
        "study_phase",
        "study_dates",
        "contact_information",
        "registry_last_updated_date",
    }


def test_snapshot_keys_match_tracked_fields() -> None:
    normalized = normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1))
    assert set(snapshot_from_normalized(normalized)) == set(TRACKED_FIELDS)


def test_unchanged_record_detects_no_changes(db_session: Session) -> None:
    trial = _insert_original(db_session)
    changes = _detect(trial, clone_study(SAMPLE_STUDY_1))
    assert changes == []


def test_recruitment_status_change_detected_with_previous_and_new(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["statusModule"]["overallStatus"] = "SUSPENDED"

    changes = _detect(trial, updated)
    assert "recruitment_status" in _changed_fields(changes)
    change = next(c for c in changes if c.field_name == "recruitment_status")
    assert change.change_type == "updated"
    assert change.previous_value["normalized"] == "RECRUITING"
    assert change.new_value["normalized"] == "SUSPENDED"


def test_title_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["identificationModule"]["officialTitle"] = "Revised Mock Title"

    changes = _detect(trial, updated)
    assert "title" in _changed_fields(changes)


def test_eligibility_criteria_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["eligibilityModule"]["eligibilityCriteria"] = (
        "Inclusion Criteria:\n- Age 21 to 70 years\n\nExclusion Criteria:\n- None\n"
    )

    changes = _detect(trial, updated)
    assert "eligibility_criteria" in _changed_fields(changes)


def test_study_location_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["contactsLocationsModule"]["locations"].append(
        {
            "facility": "Mock New Site Delhi",
            "status": "RECRUITING",
            "city": "Delhi",
            "country": "India",
        }
    )

    changes = _detect(trial, updated)
    assert "study_locations" in _changed_fields(changes)


def test_hospital_information_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["contactsLocationsModule"]["locations"][0]["facility"] = (
        "Renamed Mumbai Facility"
    )

    changes = _detect(trial, updated)
    assert "hospital_information" in _changed_fields(changes)


def test_study_phase_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["designModule"]["phases"] = ["PHASE2"]

    changes = _detect(trial, updated)
    assert "study_phase" in _changed_fields(changes)


def test_study_dates_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["statusModule"]["startDateStruct"] = {
        "date": "2025-03-01",
        "type": "ACTUAL",
    }

    changes = _detect(trial, updated)
    assert "study_dates" in _changed_fields(changes)


def test_contact_information_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["contactsLocationsModule"]["centralContacts"][0]["email"] = (
        "new-desk@mock-trial.example"
    )

    changes = _detect(trial, updated)
    assert "contact_information" in _changed_fields(changes)


def test_registry_last_updated_change_detected(db_session: Session) -> None:
    trial = _insert_original(db_session)
    updated = clone_study(SAMPLE_STUDY_1)
    updated["protocolSection"]["statusModule"]["lastUpdatePostDateStruct"] = {
        "date": "2026-12-20",
        "type": "ACTUAL",
    }

    changes = _detect(trial, updated)
    assert "registry_last_updated_date" in _changed_fields(changes)


def test_diff_snapshots_classifies_added_removed_and_updated() -> None:
    previous = {"title": None, "study_phase": {"study_phase": "PHASE3"}, "study_dates": {}}
    current = {"title": {"brief_title": "X"}, "study_phase": None, "study_dates": {}}

    changes = {c.field_name: c for c in diff_snapshots(previous, current)}
    assert changes["title"].change_type == "added"
    assert changes["study_phase"].change_type == "removed"
    assert "study_dates" not in changes
