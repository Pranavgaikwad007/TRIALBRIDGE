"""Synthetic test fixtures mirroring the ClinicalTrials.gov API v2 schema.

NOTE: These payloads are strictly mock fixtures for automated unit tests and
must NOT be ingested into production databases or presented as real trials.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

SAMPLE_STUDY_1: dict[str, Any] = {
    "protocolSection": {
        "identificationModule": {
            "nctId": "NCT00000001",
            "secondaryIdInfos": [
                {"id": "TEST-SEC-001", "type": "OTHER", "domain": "MockRegistry"}
            ],
            "briefTitle": "Mock Phase 3 Diabetes Study",
            "officialTitle": "A Mock Phase 3 Randomized Trial in Type 2 Diabetes Mellitus",
        },
        "statusModule": {
            "statusVerifiedDate": "2026-10",
            "overallStatus": "RECRUITING",
            "startDateStruct": {"date": "2025-01-15", "type": "ACTUAL"},
            "primaryCompletionDateStruct": {"date": "2028-06-30", "type": "ESTIMATED"},
            "completionDateStruct": {"date": "2029-12-31", "type": "ESTIMATED"},
            "studyFirstPostDateStruct": {"date": "2025-01-01", "type": "ACTUAL"},
            "lastUpdatePostDateStruct": {"date": "2026-11-15", "type": "ACTUAL"},
        },
        "sponsorCollaboratorsModule": {
            "leadSponsor": {"name": "Mock Medical Research Institute", "class": "OTHER"},
            "collaborators": [{"name": "Global Test Foundation", "class": "OTHER"}],
        },
        "descriptionModule": {
            "briefSummary": "Mock summary evaluating a novel glucose-lowering therapy.",
            "detailedDescription": "Detailed mock protocol description for unit testing.",
        },
        "conditionsModule": {
            "conditions": ["Type 2 Diabetes Mellitus", "Metabolic Syndrome"],
            "keywords": ["diabetes", "insulin", "glucose"],
        },
        "designModule": {
            "studyType": "INTERVENTIONAL",
            "phases": ["PHASE3"],
            "enrollmentInfo": {"count": 450, "type": "ESTIMATED"},
        },
        "armsInterventionsModule": {
            "interventions": [
                {
                    "type": "DRUG",
                    "name": "Example Compound X",
                    "description": "Once-daily oral tablet",
                }
            ]
        },
        "eligibilityModule": {
            "eligibilityCriteria": (
                "Inclusion Criteria:\n"
                "- Age 18 to 75 years\n"
                "- Confirmed diagnosis of Type 2 Diabetes Mellitus\n"
                "  with HbA1c between 7.0% and 10.5%\n\n"
                "Exclusion Criteria:\n"
                "- Pregnant or breastfeeding\n"
                "- Severe renal impairment (eGFR < 30)\n"
            ),
            "healthyVolunteers": False,
            "sex": "ALL",
            "minimumAge": "18 Years",
            "maximumAge": "75 Years",
            "stdAges": ["ADULT", "OLDER_ADULT"],
        },
        "contactsLocationsModule": {
            "centralContacts": [
                {
                    "name": "Central Study Desk",
                    "role": "CONTACT",
                    "phone": "+91-22-0000-0000",
                    "email": "contact@mock-trial.example",
                }
            ],
            "overallOfficials": [
                {
                    "name": "Dr. Test Investigator",
                    "affiliation": "Mock Medical Research Institute",
                    "role": "PRINCIPAL_INVESTIGATOR",
                }
            ],
            "locations": [
                {
                    "facility": "Mock General Hospital Mumbai",
                    "status": "RECRUITING",
                    "city": "Mumbai",
                    "state": "Maharashtra",
                    "zip": "400001",
                    "country": "India",
                    "geoPoint": {"lat": 19.076, "lon": 72.8777},
                    "contacts": [
                        {
                            "name": "Site Coordinator A",
                            "role": "CONTACT",
                            "phone": "+91-22-0000-0001",
                        }
                    ],
                },
                {
                    "facility": "Mock University Clinic",
                    "status": "NOT_YET_RECRUITING",
                    "city": "Boston",
                    "state": "Massachusetts",
                    "zip": "02114",
                    "country": "United States",
                    "geoPoint": {"lat": 42.3601, "lon": -71.0589},
                },
            ],
        },
    },
    "hasResults": False,
}

SAMPLE_STUDY_2: dict[str, Any] = {
    "protocolSection": {
        "identificationModule": {
            "nctId": "NCT00000002",
            "briefTitle": "Mock Active Not Recruiting Oncology Study",
        },
        "statusModule": {
            "overallStatus": "ACTIVE_NOT_RECRUITING",
            "startDateStruct": {"date": "2023-05", "type": "ACTUAL"},
            "lastUpdatePostDateStruct": {"date": "2026-10-01", "type": "ACTUAL"},
        },
        "descriptionModule": {
            "briefSummary": "Mock oncology trial currently in follow-up only.",
        },
        "conditionsModule": {
            "conditions": ["Breast Neoplasms"],
        },
        "designModule": {
            "studyType": "INTERVENTIONAL",
            "phases": ["PHASE2", "PHASE3"],
        },
        "contactsLocationsModule": {
            "locations": [
                {
                    "facility": "Mock Cancer Centre Pune",
                    "status": "ACTIVE_NOT_RECRUITING",
                    "city": "Pune",
                    "state": "Maharashtra",
                    "country": "India",
                }
            ]
        },
    },
    "hasResults": True,
}


def clone_study(study: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of a sample fixture."""
    return deepcopy(study)
