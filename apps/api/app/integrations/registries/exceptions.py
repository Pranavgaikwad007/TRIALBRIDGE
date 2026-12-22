"""Typed exception hierarchy for external clinical trial registries."""

from __future__ import annotations


class RegistryAPIError(Exception):
    """Base error raised when interacting with an external trial registry."""

    def __init__(self, message: str, *, registry_code: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.registry_code = registry_code
        self.status_code = status_code


class RegistryTimeoutError(RegistryAPIError):
    """Raised when a registry request times out after retries."""


class RegistryRateLimitError(RegistryAPIError):
    """Raised when a registry returns HTTP 429 and retries are exhausted."""


class RegistryNotFoundError(RegistryAPIError):
    """Raised when a requested study identifier does not exist in the registry."""


class RegistryResponseError(RegistryAPIError):
    """Raised when a registry returns malformed or unexpected payload data."""


class RegistryIntegrationPendingError(RegistryAPIError):
    """Raised when a registry connector is planned but awaiting authorised access."""
