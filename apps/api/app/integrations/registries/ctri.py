"""Pending adapter placeholder for Clinical Trials Registry - India (CTRI).

Official portal: https://ctri.nic.in/  (also mirrored at https://ctri.icmr.org.in/)
Administered by: ICMR - National Institute for Medical Statistics (NIMS)

IMPORTANT COMPLIANCE NOTES (investigated Phase 02):
- CTRI exposes a free public *web search* interface but publishes **no documented
  public REST API** for automated ingestion.
- CTRI records are redistributed through the WHO ICTRP dataset, so an authorised
  path exists via WHO ICTRP bulk downloads rather than by scraping CTRI directly.
- Do NOT bypass CAPTCHA or implement unauthorised scraping of ctri.nic.in.
- Authorised structured-data access (formal ICMR-NIMS data request, or the
  WHO ICTRP dataset) must be arranged before enabling this connector.
See docs/ctri-integration.md for the full investigation.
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

CTRI_PENDING_MESSAGE = (
    "CTRI integration is pending authorised structured-data or API access from "
    "ICMR-NIMS (https://ctri.nic.in/). Automated scraping and CAPTCHA bypassing "
    "are intentionally prohibited."
)


class CTRIConnector(BaseRegistryConnector):
    """Non-operational adapter preserving interface compatibility for future CTRI support."""

    registry_code = RegistryCode.CTRI.value
    display_name = "Clinical Trials Registry - India (CTRI)"
    base_url = "https://ctri.nic.in/"
    integration_status = RegistryIntegrationStatus.PENDING_AUTHORIZED_ACCESS
    capabilities = RegistryCapabilities()
    unsupported_operations = (
        "SEARCH_STUDIES: no documented public REST API.",
        "FETCH_STUDY: no documented public REST API.",
        "INCREMENTAL_BY_UPDATE_DATE: no automated change feed.",
        "BULK_EXPORT: no direct public bulk endpoint (use WHO ICTRP dataset instead).",
    )
    limitations = (
        "Public web search only; automated ingestion requires authorised access "
        "or the WHO ICTRP redistributed dataset."
    )

    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        raise RegistryIntegrationPendingError(
            CTRI_PENDING_MESSAGE,
            registry_code=self.registry_code,
        )

    def get_study(self, registry_id: str) -> dict[str, Any]:
        raise RegistryIntegrationPendingError(
            CTRI_PENDING_MESSAGE,
            registry_code=self.registry_code,
        )
