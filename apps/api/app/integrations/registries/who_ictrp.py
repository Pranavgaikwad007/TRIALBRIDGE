"""Pending adapter placeholder for the WHO ICTRP.

Search portal: https://trialsearch.who.int/
Platform overview: https://www.who.int/tools/clinical-trials-registry-platform

IMPORTANT COMPLIANCE NOTES (investigated Phase 02):
- WHO ICTRP is NOT a registry and does not expose a documented public REST API.
- It aggregates trial registration datasets from primary registries (including
  ClinicalTrials.gov and CTRI) and refreshes them weekly.
- Bulk data is available via the search portal's CSV/XML export and, for
  institutions, a periodically refreshed SharePoint dataset (request form on the
  ICTRP "Downloading records" page).
- The ICTRP search portal also *bridges* related records about the same trial
  across registries, which is the sanctioned mechanism for cross-registry linking.
- Do NOT crawl the portal; the ICTRP crawling service is not generally available.
Enabling this connector requires an authorised bulk dataset or explicit approval.
See docs/ctri-integration.md and docs/registry-capabilities.md.
"""

from __future__ import annotations

from typing import Any

from app.integrations.registries.base import (
    BaseRegistryConnector,
    RegistryCapabilities,
    RegistrySearchPage,
    RegistrySearchParams,
)
from app.integrations.registries.exceptions import RegistryIntegrationPendingError
from app.models.enums import RegistryCode, RegistryIntegrationStatus

WHO_ICTRP_PENDING_MESSAGE = (
    "WHO ICTRP integration is pending an authorised bulk dataset or explicit "
    "approval (https://trialsearch.who.int/). Portal crawling is not performed."
)


class WHOICTRPConnector(BaseRegistryConnector):
    """Non-operational adapter documenting WHO ICTRP capabilities and gaps."""

    registry_code = RegistryCode.WHO_ICTRP.value
    display_name = "WHO International Clinical Trials Registry Platform (ICTRP)"
    base_url = "https://trialsearch.who.int/"
    integration_status = RegistryIntegrationStatus.PENDING_AUTHORIZED_ACCESS
    capabilities = RegistryCapabilities(
        search_studies=False,
        fetch_study=False,
        server_side_status_filter=False,
        incremental_by_update_date=False,
        sort_by_update_date=False,
        bulk_export=True,
        cross_registry_linking=True,
    )
    unsupported_operations = (
        "SEARCH_STUDIES: no documented public REST API.",
        "FETCH_STUDY: no documented public REST API.",
        "INCREMENTAL_BY_UPDATE_DATE: weekly bulk refresh only, no per-record change feed.",
        "SORT_BY_UPDATE_DATE: not exposed via an API.",
    )
    limitations = (
        "Bulk CSV/XML dataset only (weekly refresh); cross-registry linking is "
        "provided by ICTRP record bridging, not an API."
    )

    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        raise RegistryIntegrationPendingError(
            WHO_ICTRP_PENDING_MESSAGE,
            registry_code=self.registry_code,
        )

    def get_study(self, registry_id: str) -> dict[str, Any]:
        raise RegistryIntegrationPendingError(
            WHO_ICTRP_PENDING_MESSAGE,
            registry_code=self.registry_code,
        )
