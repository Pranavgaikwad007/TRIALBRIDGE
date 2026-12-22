"""Clinical trial registry connector adapters."""

from app.integrations.registries.base import (
    BaseRegistryConnector,
    RegistryCapabilities,
    RegistrySearchPage,
    RegistrySearchParams,
)
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.integrations.registries.ctri import CTRIConnector
from app.integrations.registries.exceptions import (
    RegistryAPIError,
    RegistryIntegrationPendingError,
    RegistryNotFoundError,
    RegistryRateLimitError,
    RegistryResponseError,
    RegistryTimeoutError,
)
from app.integrations.registries.registry import build_connector, known_registry_codes
from app.integrations.registries.who_ictrp import WHOICTRPConnector

__all__ = [
    "BaseRegistryConnector",
    "CTRIConnector",
    "ClinicalTrialsGovConnector",
    "RegistryAPIError",
    "RegistryCapabilities",
    "RegistryIntegrationPendingError",
    "RegistryNotFoundError",
    "RegistryRateLimitError",
    "RegistryResponseError",
    "RegistrySearchPage",
    "RegistrySearchParams",
    "RegistryTimeoutError",
    "WHOICTRPConnector",
    "build_connector",
    "known_registry_codes",
]
