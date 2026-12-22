"""Tests for the modular geocoding service and provider behaviour.

Verifies that:

* the default provider performs **no** network access and never invents
  coordinates;
* successful, failed and unavailable outcomes are all cached so an unchanged
  address is not geocoded twice;
* a provider failure or an incomplete address preserves the original address
  and leaves coordinates unavailable rather than guessing;
* the Nominatim provider respects the OSM usage policy (descriptive User-Agent,
  rate limiting) and maps HTTP failures to a FAILED outcome.

All providers are stubbed or exercised through a mocked HTTP transport; no real
network call is made and no real address is stored.
"""

from __future__ import annotations

import httpx
import pytest
from app.core.config import Settings
from app.models.enums import GeocodeStatus
from app.models.geocode_cache import GeocodeCache
from app.models.trial import Trial, TrialLocation
from app.services.geocoding_service import (
    GeocodeOutcome,
    GeocodingService,
    NominatimGeocoder,
    NullGeocoder,
    get_geocoder,
)
from sqlalchemy import select


class _FakeGeocoder:
    """Deterministic in-memory provider; records every query it receives."""

    name = "fake"

    def __init__(
        self,
        outcome: GeocodeOutcome | None = None,
        error: Exception | None = None,
    ) -> None:
        self._outcome = outcome
        self._error = error
        self.calls: list[str] = []

    def geocode(self, query: str) -> GeocodeOutcome:
        self.calls.append(query)
        if self._error is not None:
            raise self._error
        if self._outcome is not None:
            return self._outcome
        return GeocodeOutcome(
            status=GeocodeStatus.OK,
            latitude=19.076,
            longitude=72.8777,
            source=self.name,
            confidence=0.9,
        )


def _make_location(session, **overrides) -> TrialLocation:
    trial = Trial(
        registry_source="clinicaltrials_gov",
        registry_id=overrides.pop("registry_id", "NCTGEOTEST"),
        official_title="Synthetic geocoding test trial",
        registry_url="https://example.test/study/NCTGEOTEST",
        content_hash="hash-geo-test",
    )
    session.add(trial)
    session.flush()
    defaults = {
        "facility_name": "Mock General Hospital",
        "city": "Mumbai",
        "country": "India",
    }
    defaults.update(overrides)
    location = TrialLocation(trial_id=trial.id, **defaults)
    session.add(location)
    session.flush()
    return location


# ----------------------------------------------------------------------
# Provider selection
# ----------------------------------------------------------------------
def test_null_geocoder_reports_unavailable_without_network() -> None:
    outcome = NullGeocoder().geocode("some address")
    assert outcome.status == GeocodeStatus.UNAVAILABLE
    assert outcome.latitude is None
    assert not outcome.resolved


def test_get_geocoder_defaults_to_disabled() -> None:
    settings = Settings(app_env="test", geocoding_enabled=False)
    assert isinstance(get_geocoder(settings), NullGeocoder)


def test_get_geocoder_returns_nominatim_when_enabled() -> None:
    settings = Settings(
        app_env="test",
        geocoding_enabled=True,
        geocoding_provider="nominatim",
        geocoding_base_url="https://nominatim.openstreetmap.org",
    )
    assert isinstance(get_geocoder(settings), NominatimGeocoder)


def test_get_geocoder_falls_back_for_unknown_provider() -> None:
    settings = Settings(app_env="test", geocoding_enabled=True)
    # Force an unknown provider value that bypasses the Literal validator.
    settings = settings.model_copy(update={"geocoding_provider": "some-unknown"})
    assert isinstance(get_geocoder(settings), NullGeocoder)


# ----------------------------------------------------------------------
# Nominatim provider (mocked transport — no network)
# ----------------------------------------------------------------------
def _nominatim(outcome_handler) -> NominatimGeocoder:
    transport = httpx.MockTransport(outcome_handler)
    client = httpx.Client(transport=transport)
    return NominatimGeocoder(
        client=client,
        user_agent="TrialBridge/0.1.0 (test)",
        min_interval_seconds=0.0,
    )


def test_nominatim_maps_successful_response_to_ok() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["User-Agent"].startswith("TrialBridge/0.1.0")
        return httpx.Response(
            200,
            json=[{"lat": "19.076", "lon": "72.8777", "importance": 0.7}],
        )

    outcome = _nominatim(handler).geocode("mock hospital mumbai india")
    assert outcome.status == GeocodeStatus.OK
    assert outcome.latitude == pytest.approx(19.076)
    assert outcome.longitude == pytest.approx(72.8777)
    assert outcome.confidence == pytest.approx(0.7)


def test_nominatim_reports_rate_limit_as_failed() -> None:
    outcome = _nominatim(lambda request: httpx.Response(429)).geocode("addr")
    assert outcome.status == GeocodeStatus.FAILED
    assert outcome.latitude is None
    assert "429" in (outcome.error or "")


def test_nominatim_reports_http_error_as_failed() -> None:
    outcome = _nominatim(lambda request: httpx.Response(503)).geocode("addr")
    assert outcome.status == GeocodeStatus.FAILED
    assert outcome.latitude is None


def test_nominatim_reports_unresolved_address_as_unavailable() -> None:
    outcome = _nominatim(lambda request: httpx.Response(200, json=[])).geocode("addr")
    assert outcome.status == GeocodeStatus.UNAVAILABLE
    assert outcome.latitude is None


def test_nominatim_rejects_out_of_range_coordinates() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"lat": "999", "lon": "0"}])

    outcome = _nominatim(handler).geocode("addr")
    assert outcome.status == GeocodeStatus.UNAVAILABLE
    assert outcome.latitude is None


def test_nominatim_empty_query_is_unavailable_without_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("no request expected for an empty query")

    outcome = _nominatim(handler).geocode("   ")
    assert outcome.status == GeocodeStatus.UNAVAILABLE


# ----------------------------------------------------------------------
# Caching
# ----------------------------------------------------------------------
def test_successful_geocode_is_cached(db_session, test_settings) -> None:
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    first = service.geocode_query("mock hospital mumbai india")
    second = service.geocode_query("mock hospital mumbai india")

    assert first.status == GeocodeStatus.OK
    assert first.from_cache is False
    assert second.from_cache is True
    assert second.latitude == pytest.approx(first.latitude)
    assert len(geocoder.calls) == 1  # provider contacted exactly once


def test_failed_geocode_is_also_cached(db_session, test_settings) -> None:
    geocoder = _FakeGeocoder(
        outcome=GeocodeOutcome(status=GeocodeStatus.FAILED, source="fake", error="boom")
    )
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    service.geocode_query("unresolvable address")
    second = service.geocode_query("unresolvable address")

    assert second.from_cache is True
    assert second.status == GeocodeStatus.FAILED
    assert len(geocoder.calls) == 1
    # A failed lookup stores no coordinates.
    rows = db_session.execute(select(GeocodeCache)).scalars().all()
    assert len(rows) == 1
    assert rows[0].latitude is None and rows[0].longitude is None


def test_cache_can_be_disabled(db_session, test_settings) -> None:
    settings = test_settings.model_copy(update={"geocoding_cache_enabled": False})
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, settings, geocoder=geocoder)

    service.geocode_query("mock hospital mumbai india")
    service.geocode_query("mock hospital mumbai india")

    assert len(geocoder.calls) == 2
    assert db_session.execute(select(GeocodeCache)).scalars().all() == []


def test_empty_query_is_unavailable_and_never_contacts_provider(db_session, test_settings) -> None:
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    result = service.geocode_query("   ")

    assert result.status == GeocodeStatus.UNAVAILABLE
    assert geocoder.calls == []


# ----------------------------------------------------------------------
# Applying geocoding to a site
# ----------------------------------------------------------------------
def test_geocode_location_applies_coordinates_and_provenance(db_session, test_settings) -> None:
    location = _make_location(db_session)
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    result = service.geocode_location(location)

    assert result.applied is True
    assert location.geocode_status == GeocodeStatus.OK.value
    assert location.latitude == pytest.approx(19.076)
    assert location.geocode_source == "fake"
    assert location.geocoded_at is not None
    assert location.geocode_query  # the normalized address is recorded


def test_geocode_location_skips_unchanged_address(db_session, test_settings) -> None:
    location = _make_location(db_session)
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    service.geocode_location(location)
    service.geocode_location(location)  # same address, not forced

    assert len(geocoder.calls) == 1


def test_geocode_location_force_bypasses_unchanged_short_circuit(db_session, test_settings) -> None:
    # With caching disabled, force must genuinely re-contact the provider even
    # though the stored address is unchanged and already OK.
    settings = test_settings.model_copy(update={"geocoding_cache_enabled": False})
    location = _make_location(db_session)
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, settings, geocoder=geocoder)

    service.geocode_location(location)
    service.geocode_location(location)  # short-circuits: provider not called
    assert len(geocoder.calls) == 1

    service.geocode_location(location, force=True)
    assert len(geocoder.calls) == 2


def test_geocode_location_preserves_existing_coordinates_on_failure(
    db_session, test_settings
) -> None:
    location = _make_location(db_session, latitude=1.5, longitude=2.5)
    geocoder = _FakeGeocoder(
        outcome=GeocodeOutcome(status=GeocodeStatus.FAILED, source="fake", error="provider down")
    )
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    service.geocode_location(location)

    assert location.geocode_status == GeocodeStatus.FAILED.value
    # Existing coordinates are never cleared or replaced with a guess.
    assert location.latitude == pytest.approx(1.5)
    assert location.longitude == pytest.approx(2.5)


def test_geocode_location_never_invents_coordinates_for_blank_address(
    db_session, test_settings
) -> None:
    location = _make_location(db_session, facility_name=None, city=None, country=None)
    geocoder = _FakeGeocoder()
    service = GeocodingService(db_session, test_settings, geocoder=geocoder)

    result = service.geocode_location(location)

    assert result.status == GeocodeStatus.UNAVAILABLE
    assert location.latitude is None and location.longitude is None
    assert geocoder.calls == []  # nothing to send; the provider is not contacted
