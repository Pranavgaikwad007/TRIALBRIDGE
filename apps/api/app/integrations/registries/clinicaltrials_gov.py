"""ClinicalTrials.gov API v2 connector implementation.

Official API documentation: https://clinicaltrials.gov/data-api/api
Base endpoint: https://clinicaltrials.gov/api/v2/studies
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

import httpx

from app.integrations.registries.base import (
    BaseRegistryConnector,
    RegistryCapabilities,
    RegistrySearchPage,
    RegistrySearchParams,
)
from app.integrations.registries.exceptions import (
    RegistryAPIError,
    RegistryNotFoundError,
    RegistryRateLimitError,
    RegistryResponseError,
    RegistryTimeoutError,
)
from app.models.enums import RegistryCode, RegistryIntegrationStatus

logger = logging.getLogger(__name__)

NCT_ID_PATTERN = re.compile(r"^NCT\d{8}$", re.IGNORECASE)
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


class ClinicalTrialsGovConnector(BaseRegistryConnector):
    """HTTP connector for the official ClinicalTrials.gov REST API v2."""

    registry_code = RegistryCode.CLINICALTRIALS_GOV.value
    display_name = "ClinicalTrials.gov"
    base_url = "https://clinicaltrials.gov/api/v2"
    integration_status = RegistryIntegrationStatus.ACTIVE
    capabilities = RegistryCapabilities(
        search_studies=True,
        fetch_study=True,
        server_side_status_filter=True,
        incremental_by_update_date=True,
        sort_by_update_date=True,
        bulk_export=True,
        cross_registry_linking=False,
    )
    unsupported_operations = (
        "Historical per-field change feeds are NOT provided: the API returns the "
        "latest version of each study and does not expose which field changed or "
        "its previous value. Field-level change detection is computed by TrialBridge "
        "by comparing successive stored payloads.",
        "Cross-registry linking is not performed by the registry itself.",
    )
    limitations = (
        "Data refreshes on weekdays only (generally by 14:00 UTC). The API caps "
        "pageSize at 1000 and message-array responses at 10,000 studies; larger "
        "extracts must be split by date range."
    )

    def __init__(
        self,
        *,
        base_url: str = "https://clinicaltrials.gov/api/v2",
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
        retry_backoff_seconds: float = 1.0,
        user_agent: str = "TrialBridge/0.1.0 (https://github.com/Pranavgaikwad007/TRIALBRIDGE)",
        client: httpx.Client | None = None,
        sleep_fn: Any = time.sleep,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.user_agent = user_agent
        self._sleep = sleep_fn
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds),
            headers={"Accept": "application/json", "User-Agent": user_agent},
            follow_redirects=True,
        )

    def close(self) -> None:
        """Close the underlying HTTP client if owned by this connector."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> ClinicalTrialsGovConnector:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def build_search_query(self, params: RegistrySearchParams) -> dict[str, str | int]:
        """Translate normalized search parameters to verified API v2 query params.

        Verified ClinicalTrials.gov API v2 parameter names:
        - `query.cond`: Condition or disease search
        - `query.locn`: Free-text location (city, state, facility, country)
        - `query.term`: General full-text query
        - `filter.overallStatus`: Comma-separated official status enum values
        - `filter.advanced`: Essie expression(s) joined with AND, e.g.
          `AREA[LocationCountry]India AND AREA[LastUpdatePostDate]RANGE[2024-01-01,MAX]`
        - `sort`: Up to two `<field>:asc|desc` keys, e.g. `LastUpdatePostDate:desc`
        - `pageSize`: 1..1000
        - `pageToken`: Opaque pagination token returned as `nextPageToken`
        - `countTotal`: `true` / `false`

        Incremental synchronization uses the documented `LastUpdatePostDate`
        search area with a RANGE source expression. The API only signals *that* a
        record changed (not which field), so TrialBridge performs its own
        field-level diffing after fetching.
        """
        if not 1 <= params.page_size <= 1000:
            raise ValueError("ClinicalTrials.gov page_size must be between 1 and 1000.")

        query: dict[str, str | int] = {"pageSize": params.page_size, "format": "json"}

        if params.condition and params.condition.strip():
            query["query.cond"] = params.condition.strip()
        if params.location and params.location.strip():
            query["query.locn"] = params.location.strip()
        if params.query_term and params.query_term.strip():
            query["query.term"] = params.query_term.strip()
        if params.statuses:
            query["filter.overallStatus"] = ",".join(status.value for status in params.statuses)

        advanced_expressions: list[str] = []
        if params.country and params.country.strip():
            country = params.country.strip().replace('"', "")
            advanced_expressions.append(
                f'AREA[LocationCountry]"{country}"'
                if " " in country
                else f"AREA[LocationCountry]{country}"
            )
        if params.updated_since is not None:
            advanced_expressions.append(
                f"AREA[LastUpdatePostDate]RANGE[{params.updated_since.isoformat()},MAX]"
            )
        if advanced_expressions:
            query["filter.advanced"] = " AND ".join(advanced_expressions)

        if params.sort and params.sort.strip():
            query["sort"] = params.sort.strip()

        if params.page_token:
            query["pageToken"] = params.page_token
        if params.count_total:
            query["countTotal"] = "true"

        return query

    def search_studies(self, params: RegistrySearchParams) -> RegistrySearchPage:
        """Fetch one page of clinical studies from `GET /api/v2/studies`."""
        query = self.build_search_query(params)
        payload = self._request_json("GET", "/studies", params=query)

        studies = payload.get("studies")
        if studies is None:
            studies = []
        if not isinstance(studies, list):
            raise RegistryResponseError(
                "ClinicalTrials.gov response field 'studies' must be a list.",
                registry_code=self.registry_code,
            )

        next_page_token = payload.get("nextPageToken")
        if next_page_token is not None and not isinstance(next_page_token, str):
            raise RegistryResponseError(
                "ClinicalTrials.gov response field 'nextPageToken' must be a string.",
                registry_code=self.registry_code,
            )

        total_count = payload.get("totalCount")
        if total_count is not None and not isinstance(total_count, int):
            total_count = None

        return RegistrySearchPage(
            studies=studies,
            next_page_token=next_page_token,
            total_count=total_count,
        )

    def get_study(self, registry_id: str) -> dict[str, Any]:
        """Fetch full study JSON from `GET /api/v2/studies/{nctId}`."""
        normalized_id = registry_id.strip().upper()
        if not NCT_ID_PATTERN.match(normalized_id):
            raise ValueError(
                f"Invalid ClinicalTrials.gov identifier '{registry_id}'. "
                "Expected format NCT########."
            )
        return self._request_json("GET", f"/studies/{normalized_id}", params={"format": "json"})

    def _compute_retry_delay(self, attempt: int, response: httpx.Response | None = None) -> float:
        if response is not None:
            retry_after = response.headers.get("Retry-After")
            if retry_after:
                try:
                    return max(0.0, min(float(retry_after), 60.0))
                except ValueError:
                    pass
        return min(self.retry_backoff_seconds * (2**attempt), 30.0)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}" if path.startswith("/") else path
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.request(method, url, params=params)
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    delay = self._compute_retry_delay(attempt)
                    logger.warning(
                        "ClinicalTrials.gov request timed out (attempt %d/%d); retrying in %.2fs",
                        attempt + 1,
                        self.max_retries + 1,
                        delay,
                    )
                    self._sleep(delay)
                    continue
                raise RegistryTimeoutError(
                    f"ClinicalTrials.gov request timed out after {attempt + 1} attempts.",
                    registry_code=self.registry_code,
                ) from exc
            except httpx.RequestError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    delay = self._compute_retry_delay(attempt)
                    logger.warning(
                        "ClinicalTrials.gov transport error (attempt %d/%d): %s; retrying in %.2fs",
                        attempt + 1,
                        self.max_retries + 1,
                        exc,
                        delay,
                    )
                    self._sleep(delay)
                    continue
                raise RegistryAPIError(
                    f"ClinicalTrials.gov network request failed: {exc}",
                    registry_code=self.registry_code,
                ) from exc

            if response.status_code == 404:
                raise RegistryNotFoundError(
                    f"Study not found at ClinicalTrials.gov ({path}).",
                    registry_code=self.registry_code,
                    status_code=404,
                )

            if response.status_code in RETRYABLE_STATUS_CODES:
                if attempt < self.max_retries:
                    delay = self._compute_retry_delay(attempt, response)
                    logger.warning(
                        "ClinicalTrials.gov returned HTTP %d (attempt %d/%d); retrying in %.2fs",
                        response.status_code,
                        attempt + 1,
                        self.max_retries + 1,
                        delay,
                    )
                    self._sleep(delay)
                    continue
                if response.status_code == 429:
                    raise RegistryRateLimitError(
                        "ClinicalTrials.gov rate limit exceeded (HTTP 429) after retries.",
                        registry_code=self.registry_code,
                        status_code=429,
                    )
                raise RegistryAPIError(
                    f"ClinicalTrials.gov returned HTTP {response.status_code} after retries.",
                    registry_code=self.registry_code,
                    status_code=response.status_code,
                )

            if response.status_code >= 400:
                excerpt = response.text[:300]
                raise RegistryAPIError(
                    f"ClinicalTrials.gov returned HTTP {response.status_code}: {excerpt}",
                    registry_code=self.registry_code,
                    status_code=response.status_code,
                )

            try:
                data = response.json()
            except ValueError as exc:
                raise RegistryResponseError(
                    "ClinicalTrials.gov returned invalid JSON.",
                    registry_code=self.registry_code,
                    status_code=response.status_code,
                ) from exc

            if not isinstance(data, dict):
                raise RegistryResponseError(
                    "ClinicalTrials.gov returned a non-object JSON payload.",
                    registry_code=self.registry_code,
                    status_code=response.status_code,
                )

            return data

        raise RegistryAPIError(
            f"ClinicalTrials.gov request failed unexpectedly: {last_error}",
            registry_code=self.registry_code,
        )
