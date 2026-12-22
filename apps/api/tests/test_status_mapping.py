"""Tests for official recruitment status mapping and CTRI pending adapter."""

from __future__ import annotations

import pytest
from app.integrations.registries.base import RegistrySearchParams
from app.integrations.registries.ctri import CTRIConnector
from app.integrations.registries.exceptions import RegistryIntegrationPendingError
from app.models.enums import RecruitmentStatus, RegistryIntegrationStatus


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("NOT_YET_RECRUITING", RecruitmentStatus.NOT_YET_RECRUITING),
        ("RECRUITING", RecruitmentStatus.RECRUITING),
        ("ENROLLING_BY_INVITATION", RecruitmentStatus.ENROLLING_BY_INVITATION),
        ("ACTIVE_NOT_RECRUITING", RecruitmentStatus.ACTIVE_NOT_RECRUITING),
        ("COMPLETED", RecruitmentStatus.COMPLETED),
        ("SUSPENDED", RecruitmentStatus.SUSPENDED),
        ("TERMINATED", RecruitmentStatus.TERMINATED),
        ("WITHDRAWN", RecruitmentStatus.WITHDRAWN),
        ("UNKNOWN", RecruitmentStatus.UNKNOWN),
        ("recruiting", RecruitmentStatus.RECRUITING),
        ("Active, not recruiting", RecruitmentStatus.UNKNOWN),
        ("active not recruiting", RecruitmentStatus.ACTIVE_NOT_RECRUITING),
        ("TEMPORARILY_NOT_AVAILABLE", RecruitmentStatus.SUSPENDED),
        ("SOME_UNRECOGNIZED_STATUS", RecruitmentStatus.UNKNOWN),
        ("", RecruitmentStatus.UNKNOWN),
        (None, RecruitmentStatus.UNKNOWN),
    ],
)
def test_recruitment_status_mapping(raw: str | None, expected: RecruitmentStatus) -> None:
    assert RecruitmentStatus.from_raw(raw) == expected


def test_active_not_recruiting_is_distinct_from_recruiting() -> None:
    assert RecruitmentStatus.ACTIVE_NOT_RECRUITING != RecruitmentStatus.RECRUITING


def test_ctri_connector_reports_pending_and_never_scrapes() -> None:
    connector = CTRIConnector()
    assert connector.integration_status == RegistryIntegrationStatus.PENDING_AUTHORIZED_ACCESS
    with pytest.raises(RegistryIntegrationPendingError):
        connector.search_studies(RegistrySearchParams(condition="diabetes"))
    with pytest.raises(RegistryIntegrationPendingError):
        connector.get_study("CTRI/2025/01/000001")
