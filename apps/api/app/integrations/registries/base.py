"""Abstract registry adapter interface for multi-registry ingestion.

Registries do not expose identical capabilities. Each adapter declares the
subset of operations it genuinely supports via `capabilities`, and documents
unsupported operations in `unsupported_operations`. Callers must never assume
that every registry supports search, single-study fetch, or incremental sync.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.models.enums import RecruitmentStatus, RegistryCapability, RegistryIntegrationStatus


@dataclass(frozen=True, slots=True)
class RegistryCapabilities:
    """Explicit declaration of the operations a registry adapter supports."""

    search_studies: bool = False
    fetch_study: bool = False
    server_side_status_filter: bool = False
    incremental_by_update_date: bool = False
    sort_by_update_date: bool = False
    bulk_export: bool = False
    cross_registry_linking: bool = False

    def supported(self) -> tuple[RegistryCapability, ...]:
        """Return the enum values for the capabilities actually supported."""
        mapping: tuple[tuple[bool, RegistryCapability], ...] = (
            (self.search_studies, RegistryCapability.SEARCH_STUDIES),
            (self.fetch_study, RegistryCapability.FETCH_STUDY),
            (self.server_side_status_filter, RegistryCapability.SERVER_SIDE_STATUS_FILTER),
            (self.incremental_by_update_date, RegistryCapability.INCREMENTAL_BY_UPDATE_DATE),
            (self.sort_by_update_date, RegistryCapability.SORT_BY_UPDATE_DATE),
            (self.bulk_export, RegistryCapability.BULK_EXPORT),
            (self.cross_registry_linking, RegistryCapability.CROSS_REGISTRY_LINKING),
        )
        return tuple(capability for enabled, capability in mapping if enabled)

    def unsupported(self) -> tuple[RegistryCapability, ...]:
        """Return the enum values for capabilities that are NOT supported."""
        supported = set(self.supported())
        return tuple(capability for capability in RegistryCapability if capability not in supported)


@dataclass(frozen=True, slots=True)
class RegistrySearchParams:
    """Common search/filter contract passed to registry connectors."""

    condition: str | None = None
    statuses: tuple[RecruitmentStatus, ...] = ()
    country: str | None = None
    location: str | None = None
    query_term: str | None = None
    page_size: int = 25
    page_token: str | None = None
    count_total: bool = False
    # Inclusive lower bound on the registry's last-updated date for incremental
    # synchronization. Only registries advertising INCREMENTAL_BY_UPDATE_DATE
    # honour this; others must ignore it rather than silently mis-filtering.
    updated_since: date | None = None
    # Optional registry-native sort expression (e.g. "LastUpdatePostDate:desc").
    sort: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RegistrySearchPage:
    """Single paginated response returned by a registry connector."""

    studies: list[dict[str, Any]]
    next_page_token: str | None = None
    total_count: int | None = None


class BaseRegistryConnector(ABC):
    """Interface implemented by every clinical trial registry adapter.

    Adding a new registry (e.g., CTRI or WHO ICTRP once authorised structured
    access is available) requires implementing this interface and plugging it
    into the ingestion service without altering core normalization or
    persistence code.
    """

    registry_code: str
    display_name: str
    base_url: str
    integration_status: RegistryIntegrationStatus
    capabilities: RegistryCapabilities = RegistryCapabilities()
    unsupported_operations: tuple[str, ...] = ()
    limitations: str | None = None

    @abstractmethod
    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        """Fetch a single page of studies matching the given parameters."""

    @abstractmethod
    def get_study(self, registry_id: str) -> dict[str, Any]:
        """Fetch full raw study details for a single registry identifier."""

    def supports(self, capability: RegistryCapability) -> bool:
        """Return True when this adapter supports the given capability."""
        return capability in self.capabilities.supported()

    def get_source_metadata(self) -> dict[str, Any]:
        """Return stable provenance metadata describing this registry source."""
        return {
            "registry_code": self.registry_code,
            "display_name": self.display_name,
            "base_url": self.base_url,
            "integration_status": self.integration_status.value,
            "capabilities": [capability.value for capability in self.capabilities.supported()],
            "unsupported_operations": list(self.unsupported_operations)
            or [capability.value for capability in self.capabilities.unsupported()],
            "limitations": self.limitations,
        }

    def iter_studies(
        self,
        params: RegistrySearchParams,
        *,
        max_studies: int | None = None,
        max_pages: int | None = None,
    ) -> Iterator[RegistrySearchPage]:
        """Iterate through paginated search responses up to optional caps."""
        collected = 0
        pages = 0
        page_token = params.page_token

        while True:
            if max_pages is not None and pages >= max_pages:
                break
            if max_studies is not None and collected >= max_studies:
                break

            effective_page_size = params.page_size
            if max_studies is not None:
                remaining = max_studies - collected
                effective_page_size = min(effective_page_size, remaining)

            request_params = RegistrySearchParams(
                condition=params.condition,
                statuses=params.statuses,
                country=params.country,
                location=params.location,
                query_term=params.query_term,
                page_size=effective_page_size,
                page_token=page_token,
                count_total=params.count_total if pages == 0 else False,
                updated_since=params.updated_since,
                sort=params.sort,
                extra=params.extra,
            )
            page = self.search_studies(request_params)
            pages += 1
            collected += len(page.studies)
            yield page

            if not page.next_page_token or not page.studies:
                break
            page_token = page.next_page_token
