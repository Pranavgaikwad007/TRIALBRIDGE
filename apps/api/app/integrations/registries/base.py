"""Abstract registry adapter interface for multi-registry ingestion."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from app.models.enums import RecruitmentStatus, RegistryIntegrationStatus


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
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RegistrySearchPage:
    """Single paginated response returned by a registry connector."""

    studies: list[dict[str, Any]]
    next_page_token: str | None = None
    total_count: int | None = None


class BaseRegistryConnector(ABC):
    """Interface implemented by every clinical trial registry adapter.

    Adding a new registry (e.g., CTRI once authorised structured access is
    available) requires implementing this interface and plugging it into the
    ingestion service without altering core normalization or persistence code.
    """

    registry_code: str
    display_name: str
    base_url: str
    integration_status: RegistryIntegrationStatus

    @abstractmethod
    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        """Fetch a single page of studies matching the given parameters."""

    @abstractmethod
    def get_study(self, registry_id: str) -> dict[str, Any]:
        """Fetch full raw study details for a single registry identifier."""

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
                extra=params.extra,
            )
            page = self.search_studies(request_params)
            pages += 1
            collected += len(page.studies)
            yield page

            if not page.next_page_token or not page.studies:
                break
            page_token = page.next_page_token
