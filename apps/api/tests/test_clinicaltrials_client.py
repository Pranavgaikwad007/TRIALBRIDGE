"""Tests for ClinicalTrialsGovConnector using mocked HTTP transport."""

from __future__ import annotations

import httpx
import pytest
from app.integrations.registries.base import RegistrySearchParams
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.integrations.registries.exceptions import (
    RegistryAPIError,
    RegistryNotFoundError,
    RegistryRateLimitError,
    RegistryResponseError,
    RegistryTimeoutError,
)
from app.models.enums import RecruitmentStatus

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, SAMPLE_STUDY_2


def _make_connector(
    handler: object,
    *,
    max_retries: int = 2,
    sleep_calls: list[float] | None = None,
) -> ClinicalTrialsGovConnector:
    transport = httpx.MockTransport(handler)  # type: ignore[arg-type]
    client = httpx.Client(transport=transport, base_url="https://clinicaltrials.gov/api/v2")
    recorder = sleep_calls if sleep_calls is not None else []
    return ClinicalTrialsGovConnector(
        client=client,
        max_retries=max_retries,
        retry_backoff_seconds=0.01,
        sleep_fn=recorder.append,
    )


def test_build_search_query_maps_official_parameters() -> None:
    connector = _make_connector(lambda req: httpx.Response(200, json={"studies": []}))
    query = connector.build_search_query(
        RegistrySearchParams(
            condition="breast cancer",
            statuses=(RecruitmentStatus.RECRUITING, RecruitmentStatus.NOT_YET_RECRUITING),
            country="United States",
            location="Boston",
            query_term="HER2",
            page_size=20,
            page_token="tok-123",
            count_total=True,
        )
    )
    assert query["query.cond"] == "breast cancer"
    assert query["filter.overallStatus"] == "RECRUITING,NOT_YET_RECRUITING"
    assert query["filter.advanced"] == 'AREA[LocationCountry]"United States"'
    assert query["query.locn"] == "Boston"
    assert query["query.term"] == "HER2"
    assert query["pageSize"] == 20
    assert query["pageToken"] == "tok-123"
    assert query["countTotal"] == "true"


def test_pagination_across_multiple_pages() -> None:
    seen_tokens: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        token = request.url.params.get("pageToken")
        seen_tokens.append(token)
        if token is None:
            return httpx.Response(
                200,
                json={
                    "studies": [SAMPLE_STUDY_1],
                    "nextPageToken": "page-2-token",
                    "totalCount": 2,
                },
            )
        return httpx.Response(200, json={"studies": [SAMPLE_STUDY_2]})

    connector = _make_connector(handler)
    pages = list(
        connector.iter_studies(
            RegistrySearchParams(condition="cancer", page_size=1, count_total=True),
            max_studies=10,
            max_pages=5,
        )
    )
    assert len(pages) == 2
    assert seen_tokens == [None, "page-2-token"]
    assert pages[0].studies[0]["protocolSection"]["identificationModule"]["nctId"] == "NCT00000001"
    assert pages[1].studies[0]["protocolSection"]["identificationModule"]["nctId"] == "NCT00000002"


def test_get_study_and_invalid_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v2/studies/NCT00000001"
        return httpx.Response(200, json=SAMPLE_STUDY_1)

    connector = _make_connector(handler)
    result = connector.get_study("nct00000001")
    assert result["protocolSection"]["identificationModule"]["nctId"] == "NCT00000001"

    with pytest.raises(ValueError):
        connector.get_study("INVALID-ID")


def test_rate_limit_retries_then_succeeds() -> None:
    attempts = 0
    sleeps: list[float] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "2"}, text="Too Many Requests")
        return httpx.Response(200, json={"studies": [SAMPLE_STUDY_1]})

    connector = _make_connector(handler, max_retries=2, sleep_calls=sleeps)
    page = connector.search_studies(RegistrySearchParams(condition="diabetes"))
    assert len(page.studies) == 1
    assert attempts == 2
    assert sleeps == [2.0]


def test_rate_limit_exhausted_raises() -> None:
    connector = _make_connector(
        lambda _req: httpx.Response(429, text="Rate limited"),
        max_retries=1,
    )
    with pytest.raises(RegistryRateLimitError):
        connector.search_studies(RegistrySearchParams(condition="diabetes"))


def test_timeout_raises_after_retries() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    connector = _make_connector(handler, max_retries=1)
    with pytest.raises(RegistryTimeoutError):
        connector.search_studies(RegistrySearchParams(condition="diabetes"))


def test_server_error_and_not_found_and_malformed_json() -> None:
    conn_500 = _make_connector(lambda _req: httpx.Response(503, text="unavailable"), max_retries=1)
    with pytest.raises(RegistryAPIError):
        conn_500.search_studies(RegistrySearchParams())

    conn_404 = _make_connector(lambda _req: httpx.Response(404, text="not found"))
    with pytest.raises(RegistryNotFoundError):
        conn_404.get_study("NCT99999999")

    conn_bad_json = _make_connector(lambda _req: httpx.Response(200, text="<html>oops</html>"))
    with pytest.raises(RegistryResponseError):
        conn_bad_json.search_studies(RegistrySearchParams())

    conn_bad_shape = _make_connector(
        lambda _req: httpx.Response(200, json={"studies": "not-a-list"})
    )
    with pytest.raises(RegistryResponseError):
        conn_bad_shape.search_studies(RegistrySearchParams())
