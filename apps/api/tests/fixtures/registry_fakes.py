"""Reusable fake registry connector implementations for Phase 02 tests.

These adapters never touch the network; they return canned studies so
synchronization orchestration, retries, and adapter behaviour can be tested
deterministically with mocked responses.
"""

from __future__ import annotations

from typing import Any

from app.integrations.registries.base import (
    BaseRegistryConnector,
    RegistryCapabilities,
    RegistrySearchPage,
    RegistrySearchParams,
)
from app.integrations.registries.exceptions import (
    RegistryAPIError,
    RegistryIntegrationPendingError,
)
from app.models.enums import RegistryCode, RegistryIntegrationStatus
from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, clone_study


class FakeClinicalTrialsConnector(BaseRegistryConnector):
    """In-memory connector returning canned studies without any network call."""

    registry_code = RegistryCode.CLINICALTRIALS_GOV.value
    display_name = "ClinicalTrials.gov (Fake)"
    base_url = "https://clinicaltrials.gov/api/v2"
    integration_status = RegistryIntegrationStatus.ACTIVE
    capabilities = RegistryCapabilities(
        search_studies=True,
        fetch_study=True,
        server_side_status_filter=True,
        incremental_by_update_date=True,
        sort_by_update_date=True,
    )

    def __init__(
        self,
        studies: list[dict[str, Any]] | None = None,
        *,
        fail_times: int = 0,
    ) -> None:
        self._studies = studies if studies is not None else [clone_study(SAMPLE_STUDY_1)]
        self._fail_times = fail_times
        self.calls = 0
        self.closed = False

    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        self.calls += 1
        if self.calls <= self._fail_times:
            raise RegistryAPIError("simulated transient failure", registry_code=self.registry_code)
        return RegistrySearchPage(studies=[clone_study(study) for study in self._studies])

    def get_study(self, registry_id: str) -> dict[str, Any]:
        raise NotImplementedError

    def close(self) -> None:
        self.closed = True


class UnsupportedRegistryConnector(BaseRegistryConnector):
    """Adapter declaring no automated search capability (mirrors CTRI / WHO ICTRP)."""

    registry_code = RegistryCode.CTRI.value
    display_name = "Unsupported Registry (Fake)"
    base_url = "https://ctri.nic.in/"
    integration_status = RegistryIntegrationStatus.PENDING_AUTHORIZED_ACCESS
    capabilities = RegistryCapabilities()

    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        raise RegistryIntegrationPendingError(
            "No authorised automated access.", registry_code=self.registry_code
        )

    def get_study(self, registry_id: str) -> dict[str, Any]:
        raise RegistryIntegrationPendingError(
            "No authorised automated access.", registry_code=self.registry_code
        )


__all__ = ["FakeClinicalTrialsConnector", "UnsupportedRegistryConnector"]
