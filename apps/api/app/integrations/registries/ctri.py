"""Pending adapter placeholder for Clinical Trials Registry - India (CTRI).

Official portal: https://ctri.nic.in/

IMPORTANT COMPLIANCE NOTES:
- CTRI does not currently provide a confirmed public REST API for TrialBridge.
- Do NOT bypass CAPTCHA or implement unauthorised scraping against ctri.nic.in.
- Authorised structured-data access (e.g., official export agreements, WHO ICTRP
  structured feeds, or formal ICMR-NIMS API access) must be investigated and
  approved before enabling this connector.
See docs/ctri-integration.md for full details.
"""

from __future__ import annotations

from typing import Any

from app.integrations.registries.base import (
    BaseRegistryConnector,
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
