"""Tests for the modular registry adapter architecture and capability declarations."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.integrations.registries.base import RegistrySearchParams
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.integrations.registries.ctri import CTRIConnector
from app.integrations.registries.exceptions import (
    RegistryAPIError,
    RegistryIntegrationPendingError,
)
from app.integrations.registries.registry import (
    adapter_metadata,
    build_connector,
    known_registry_codes,
)
from app.integrations.registries.who_ictrp import WHOICTRPConnector
from app.models.enums import RegistryCapability, RegistryIntegrationStatus


def test_known_registry_codes_covers_supported_and_planned() -> None:
    codes = set(known_registry_codes())
    assert {"clinicaltrials_gov", "ctri", "who_ictrp"}.issubset(codes)


def test_clinicaltrials_adapter_declares_full_api_capabilities() -> None:
    metadata = adapter_metadata("clinicaltrials_gov")
    assert metadata is not None
    assert "SEARCH_STUDIES" in metadata["capabilities"]
    assert "FETCH_STUDY" in metadata["capabilities"]
    assert "INCREMENTAL_BY_UPDATE_DATE" in metadata["capabilities"]
    assert "SORT_BY_UPDATE_DATE" in metadata["capabilities"]
    assert metadata["integration_status"] == RegistryIntegrationStatus.ACTIVE.value


def test_ctri_adapter_documents_unsupported_operations() -> None:
    metadata = adapter_metadata("ctri")
    assert metadata is not None
    assert metadata["capabilities"] == []
    assert metadata["integration_status"] == (
        RegistryIntegrationStatus.PENDING_AUTHORIZED_ACCESS.value
    )
    assert metadata["unsupported_operations"]
    assert metadata["limitations"]


def test_who_ictrp_adapter_declares_bulk_export_only() -> None:
    metadata = adapter_metadata("who_ictrp")
    assert metadata is not None
    assert metadata["capabilities"] == ["BULK_EXPORT", "CROSS_REGISTRY_LINKING"]
    assert "SEARCH_STUDIES" not in metadata["capabilities"]


def test_adapter_metadata_unknown_code_returns_none() -> None:
    assert adapter_metadata("not_a_registry") is None


def test_build_connector_returns_expected_adapter_types(test_settings: Settings) -> None:
    assert isinstance(
        build_connector("clinicaltrials_gov", test_settings), ClinicalTrialsGovConnector
    )
    assert isinstance(build_connector("ctri", test_settings), CTRIConnector)
    assert isinstance(build_connector("who_ictrp", test_settings), WHOICTRPConnector)


def test_build_connector_unknown_code_raises_registry_error(test_settings: Settings) -> None:
    with pytest.raises(RegistryAPIError):
        build_connector("not_a_registry", test_settings)


def test_pending_adapters_raise_integration_pending_rather_than_faking_data() -> None:
    with pytest.raises(RegistryIntegrationPendingError):
        CTRIConnector().search_studies(RegistrySearchParams())
    with pytest.raises(RegistryIntegrationPendingError):
        CTRIConnector().get_study("CTRI/2026/01/000001")
    with pytest.raises(RegistryIntegrationPendingError):
        WHOICTRPConnector().search_studies(RegistrySearchParams())


def test_capability_helpers_reflect_support() -> None:
    pending = CTRIConnector()
    assert pending.supports(RegistryCapability.SEARCH_STUDIES) is False
    assert RegistryCapability.SEARCH_STUDIES in pending.capabilities.unsupported()

    metadata = pending.get_source_metadata()
    assert metadata["registry_code"] == "ctri"
    assert metadata["unsupported_operations"]


def test_clinicaltrials_adapter_supports_incremental_and_bulk_not_cross_linking() -> None:
    adapter = ClinicalTrialsGovConnector()
    try:
        assert adapter.supports(RegistryCapability.INCREMENTAL_BY_UPDATE_DATE) is True
        assert adapter.supports(RegistryCapability.BULK_EXPORT) is True
        assert adapter.supports(RegistryCapability.CROSS_REGISTRY_LINKING) is False
    finally:
        adapter.close()
