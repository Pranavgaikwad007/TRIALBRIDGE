"""Registry adapter factory resolving connectors by registry code."""

from __future__ import annotations

from typing import Any

from app.core.config import Settings
from app.integrations.registries.base import BaseRegistryConnector
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.integrations.registries.ctri import CTRIConnector
from app.integrations.registries.exceptions import RegistryAPIError
from app.integrations.registries.who_ictrp import WHOICTRPConnector
from app.models.enums import RegistryCode

# Adapter classes keyed by registry code. Class-level attributes are read for
# metadata without instantiating connectors (which would open HTTP clients).
_ADAPTER_CLASSES: dict[str, type[BaseRegistryConnector]] = {
    RegistryCode.CLINICALTRIALS_GOV.value: ClinicalTrialsGovConnector,
    RegistryCode.CTRI.value: CTRIConnector,
    RegistryCode.WHO_ICTRP.value: WHOICTRPConnector,
}


def build_connector(
    registry_code: str,
    settings: Settings,
    *,
    client: object | None = None,
) -> BaseRegistryConnector:
    """Return an adapter instance for the given registry code.

    Raised `RegistryAPIError` for unknown codes so callers can convert it into a
    4xx response rather than silently no-op.
    """
    if registry_code == RegistryCode.CLINICALTRIALS_GOV.value:
        kwargs: dict[str, object] = {
            "base_url": settings.clinicaltrials_api_base_url,
            "timeout_seconds": settings.clinicaltrials_timeout_seconds,
            "max_retries": settings.clinicaltrials_max_retries,
            "retry_backoff_seconds": settings.clinicaltrials_retry_backoff_seconds,
            "user_agent": settings.clinicaltrials_user_agent,
        }
        if client is not None:
            kwargs["client"] = client
        return ClinicalTrialsGovConnector(**kwargs)  # type: ignore[arg-type]
    if registry_code == RegistryCode.CTRI.value:
        return CTRIConnector()
    if registry_code == RegistryCode.WHO_ICTRP.value:
        return WHOICTRPConnector()
    raise RegistryAPIError(
        f"Unknown registry code '{registry_code}'.",
        registry_code=registry_code,
    )


def known_registry_codes() -> tuple[str, ...]:
    """Return the registry codes with a registered adapter."""
    return tuple(code.value for code in RegistryCode)


def adapter_metadata(registry_code: str) -> dict[str, Any] | None:
    """Return declared capabilities/metadata for a registry without connecting.

    Returns ``None`` for unknown codes so callers can distinguish "no adapter"
    from "adapter present but unsupported operations".
    """
    connector_cls = _ADAPTER_CLASSES.get(registry_code)
    if connector_cls is None:
        return None
    capabilities = connector_cls.capabilities
    return {
        "registry_code": registry_code,
        "display_name": connector_cls.display_name,
        "base_url": connector_cls.base_url,
        "integration_status": connector_cls.integration_status.value,
        "capabilities": [capability.value for capability in capabilities.supported()],
        "unsupported_operations": list(connector_cls.unsupported_operations)
        or [capability.value for capability in capabilities.unsupported()],
        "limitations": connector_cls.limitations,
    }
