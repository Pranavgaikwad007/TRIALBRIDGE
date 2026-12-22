"""Tests for ClinicalTrials.gov normalization and eligibility criteria parsing."""

from __future__ import annotations

from datetime import date

import pytest
from app.models.enums import HospitalAvailabilityStatus, RecruitmentStatus, RegistryCode
from app.services.eligibility_parser import parse_eligibility_criteria
from app.services.normalizer import (
    TrialNormalizationError,
    normalize_clinicaltrials_gov_study,
)

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, SAMPLE_STUDY_2, clone_study


def test_normalize_full_study() -> None:
    normalized = normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1))

    assert normalized.registry_source == RegistryCode.CLINICALTRIALS_GOV.value
    assert normalized.registry_id == "NCT00000001"
    assert normalized.official_title.startswith("A Mock Phase 3")
    assert normalized.brief_title == "Mock Phase 3 Diabetes Study"
    assert normalized.conditions == ["Type 2 Diabetes Mellitus", "Metabolic Syndrome"]
    assert normalized.study_type == "INTERVENTIONAL"
    assert normalized.phases == ["PHASE3"]
    assert normalized.study_phase == "PHASE3"
    assert normalized.recruitment_status == RecruitmentStatus.RECRUITING
    assert normalized.enrollment_count == 450
    assert normalized.lead_sponsor_name == "Mock Medical Research Institute"
    assert normalized.start_date == date(2025, 1, 15)
    assert normalized.completion_date == date(2029, 12, 31)
    assert normalized.registry_last_updated_date == date(2026, 11, 15)
    assert normalized.registry_url == "https://clinicaltrials.gov/study/NCT00000001"
    assert normalized.has_results is False
    assert normalized.raw_payload["protocolSection"]["identificationModule"]["nctId"] == "NCT00000001"

    assert len(normalized.inclusion_criteria) == 2
    assert "HbA1c between 7.0% and 10.5%" in normalized.inclusion_criteria[1]
    assert len(normalized.exclusion_criteria) == 2

    assert len(normalized.locations) == 2
    mumbai = normalized.locations[0]
    assert mumbai.facility_name == "Mock General Hospital Mumbai"
    assert mumbai.country == "India"
    assert mumbai.city == "Mumbai"
    assert mumbai.registry_site_status == "RECRUITING"
    assert mumbai.hospital_availability_status == HospitalAvailabilityStatus.UNVERIFIED
    assert len(mumbai.contacts) == 1
    assert len(normalized.central_contacts) == 1
    assert len(normalized.content_hash) == 64


def test_normalize_partial_date_does_not_fabricate_day() -> None:
    normalized = normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_2))
    assert normalized.start_date is None
    assert normalized.start_date_raw == "2023-05"
    assert normalized.study_phase == "PHASE2, PHASE3"
    assert normalized.recruitment_status == RecruitmentStatus.ACTIVE_NOT_RECRUITING
    assert normalized.official_title == "Mock Active Not Recruiting Oncology Study"
    assert normalized.locations[0].hospital_availability_status == (
        HospitalAvailabilityStatus.UNVERIFIED
    )


def test_normalize_missing_required_fields_raises() -> None:
    with pytest.raises(TrialNormalizationError):
        normalize_clinicaltrials_gov_study({})

    missing_title = {
        "protocolSection": {
            "identificationModule": {"nctId": "NCT99999999"},
        }
    }
    with pytest.raises(TrialNormalizationError):
        normalize_clinicaltrials_gov_study(missing_title)


def test_normalize_malformed_nested_types_handled_safely() -> None:
    malformed = {
        "protocolSection": {
            "identificationModule": {
                "nctId": "nct12345678",
                "briefTitle": "Minimal Study",
                "secondaryIdInfos": "not-a-list",
            },
            "statusModule": {
                "overallStatus": "UNKNOWN_WEIRD_VALUE",
                "startDateStruct": {"date": "not-a-date"},
            },
            "conditionsModule": {"conditions": ["Asthma", None, 123]},
            "designModule": {"enrollmentInfo": {"count": "not-an-int"}},
            "contactsLocationsModule": {"locations": ["bad-entry", {"city": "Delhi"}]},
        }
    }
    normalized = normalize_clinicaltrials_gov_study(malformed)
    assert normalized.registry_id == "NCT12345678"
    assert normalized.recruitment_status == RecruitmentStatus.UNKNOWN
    assert normalized.conditions == ["Asthma"]
    assert normalized.enrollment_count is None
    assert normalized.start_date is None
    assert normalized.start_date_raw == "not-a-date"
    assert len(normalized.locations) == 1
    assert normalized.locations[0].city == "Delhi"
    assert normalized.locations[0].hospital_availability_status == (
        HospitalAvailabilityStatus.UNVERIFIED
    )


def test_eligibility_parser_without_headings() -> None:
    inc, exc = parse_eligibility_criteria("Adults diagnosed with hypertension only.")
    assert inc == []
    assert exc == []

    inc2, exc2 = parse_eligibility_criteria(
        "**Key Inclusion Criteria:**\n1. Age >= 18\n\n**Exclusion Criteria:**\n* Active infection"
    )
    assert inc2 == ["Age >= 18"]
    assert exc2 == ["Active infection"]
