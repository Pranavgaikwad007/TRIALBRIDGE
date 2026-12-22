"""Modular geocoding service for research-centre addresses.

The service converts a research centre's *public* address into coordinates using
a configurable provider, caches every outcome, and records provenance. It never
invents coordinates: when an address is incomplete, invalid, or the provider
cannot resolve it, the original address is preserved and the coordinates remain
unavailable.

Design rules enforced here:

* **Providers are pluggable.** ``Geocoder`` is a small protocol; the default
  ``NullGeocoder`` performs no network access and reports every lookup as
  UNAVAILABLE, so TrialBridge works out of the box without a geocoding provider
  and without sending any address to a third party.
* **Terms and rate limits are respected.** The built-in ``NominatimGeocoder``
  sends a descriptive User-Agent (required by the OSM Foundation usage policy)
  and enforces a minimum delay between requests.
* **Results are cached.** Successful, failed and unavailable outcomes are cached
  by a hash of the normalized address so an unchanged address is never geocoded
  twice.
* **Patient addresses are never geocoded.** Only publicly provided
  research-centre addresses are ever passed to a provider.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.base import utc_now
from app.models.enums import GeocodeStatus
from app.models.geocode_cache import GeocodeCache
from app.models.trial import TrialLocation
from app.services.geo import is_valid_coordinates
from app.services.site_normalization import build_geocode_query, geocode_query_hash

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GeocodeOutcome:
    """Result of a single geocoding attempt."""

    status: GeocodeStatus
    latitude: float | None = None
    longitude: float | None = None
    source: str | None = None
    confidence: float | None = None
    error: str | None = None

    @property
    def resolved(self) -> bool:
        return self.status == GeocodeStatus.OK and self.latitude is not None


@runtime_checkable
class Geocoder(Protocol):
    """A pluggable geocoding provider."""

    name: str

    def geocode(self, query: str) -> GeocodeOutcome:  # pragma: no cover - protocol
        ...


class NullGeocoder:
    """Provider used when geocoding is disabled or unconfigured.

    It performs no network access and reports every lookup as UNAVAILABLE, so no
    address ever leaves the process and no coordinate is ever fabricated.
    """

    name = "none"

    def geocode(self, query: str) -> GeocodeOutcome:
        return GeocodeOutcome(
            status=GeocodeStatus.UNAVAILABLE,
            source=self.name,
            error="No geocoding provider is configured (GEOCODING_PROVIDER=none).",
        )


class NominatimGeocoder:
    """OpenStreetMap Nominatim provider.

    Nominatim's usage policy requires a descriptive User-Agent and at most one
    request per second; both are enforced here. Results are returned under the
    ODbL licence and must be attributed to OpenStreetMap.
    """

    name = "nominatim"

    def __init__(
        self,
        *,
        base_url: str = "https://nominatim.openstreetmap.org",
        user_agent: str = "TrialBridge/0.1.0",
        timeout_seconds: float = 10.0,
        min_interval_seconds: float = 1.0,
        client: httpx.Client | None = None,
        sleep_fn: Any = time.sleep,
        monotonic_fn: Any = time.monotonic,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.min_interval_seconds = max(0.0, min_interval_seconds)
        self._client = client
        self._sleep = sleep_fn
        self._monotonic = monotonic_fn
        self._last_request_at: float | None = None

    def _respect_rate_limit(self) -> None:
        if self.min_interval_seconds <= 0 or self._last_request_at is None:
            return
        elapsed = self._monotonic() - self._last_request_at
        remaining = self.min_interval_seconds - elapsed
        if remaining > 0:
            self._sleep(remaining)

    def geocode(self, query: str) -> GeocodeOutcome:
        if not query.strip():
            return GeocodeOutcome(
                status=GeocodeStatus.UNAVAILABLE,
                source=self.name,
                error="No address text available to geocode.",
            )
        self._respect_rate_limit()
        owns_client = self._client is None
        client = self._client or httpx.Client(
            timeout=self.timeout_seconds, headers={"User-Agent": self.user_agent}
        )
        try:
            response = client.get(
                f"{self.base_url}/search",
                params={"q": query, "format": "jsonv2", "limit": 1},
                headers={"User-Agent": self.user_agent},
            )
            self._last_request_at = self._monotonic()
            if response.status_code == 429:
                return GeocodeOutcome(
                    status=GeocodeStatus.FAILED,
                    source=self.name,
                    error="Geocoding provider rate limit reached (HTTP 429).",
                )
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            return GeocodeOutcome(
                status=GeocodeStatus.FAILED,
                source=self.name,
                error=f"Geocoding provider request failed: {exc}",
            )
        except ValueError as exc:
            return GeocodeOutcome(
                status=GeocodeStatus.FAILED,
                source=self.name,
                error=f"Geocoding provider returned an unreadable response: {exc}",
            )
        finally:
            if owns_client:
                client.close()

        if not isinstance(payload, list) or not payload:
            return GeocodeOutcome(
                status=GeocodeStatus.UNAVAILABLE,
                source=self.name,
                error="Address could not be resolved by the geocoding provider.",
            )
        first = payload[0]
        if not isinstance(first, dict):
            return GeocodeOutcome(
                status=GeocodeStatus.UNAVAILABLE,
                source=self.name,
                error="Address could not be resolved by the geocoding provider.",
            )
        try:
            latitude = float(first["lat"])
            longitude = float(first["lon"])
        except (KeyError, TypeError, ValueError):
            return GeocodeOutcome(
                status=GeocodeStatus.UNAVAILABLE,
                source=self.name,
                error="Provider response did not contain usable coordinates.",
            )
        if not is_valid_coordinates(latitude, longitude):
            return GeocodeOutcome(
                status=GeocodeStatus.UNAVAILABLE,
                source=self.name,
                error="Provider returned out-of-range coordinates.",
            )
        confidence = _extract_confidence(first)
        return GeocodeOutcome(
            status=GeocodeStatus.OK,
            latitude=latitude,
            longitude=longitude,
            source=self.name,
            confidence=confidence,
        )


def _extract_confidence(record: dict[str, Any]) -> float | None:
    """Best-effort confidence from a provider record (Numeratim ``importance``)."""
    for key in ("importance", "confidence"):
        value = record.get(key)
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if 0.0 <= number <= 1.0:
            return number
    return None


def get_geocoder(settings: Settings) -> Geocoder:
    """Build the configured geocoding provider.

    Geocoding is disabled by default; when enabled with an unknown provider the
    service falls back to ``NullGeocoder`` rather than silently doing nothing or
    making an unexpected request.
    """
    if not settings.geocoding_enabled or settings.geocoding_provider == "none":
        return NullGeocoder()
    if settings.geocoding_provider == "nominatim":
        return NominatimGeocoder(
            base_url=settings.geocoding_base_url,
            user_agent=settings.geocoding_user_agent,
            timeout_seconds=settings.geocoding_timeout_seconds,
            min_interval_seconds=settings.geocoding_min_interval_seconds,
        )
    logger.warning(
        "Unknown GEOCODING_PROVIDER=%r; falling back to no-geocoding mode.",
        settings.geocoding_provider,
    )
    return NullGeocoder()


@dataclass(frozen=True)
class GeocodeResult:
    """Outcome of geocoding applied to one research-centre address."""

    status: GeocodeStatus
    latitude: float | None = None
    longitude: float | None = None
    source: str | None = None
    confidence: float | None = None
    query: str | None = None
    from_cache: bool = False
    applied: bool = False
    error: str | None = None


class GeocodingService:
    """Resolves research-centre addresses to coordinates, with caching."""

    def __init__(
        self,
        session: Session,
        settings: Settings | None = None,
        *,
        geocoder: Geocoder | None = None,
    ) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.geocoder = geocoder or get_geocoder(self.settings)

    # ------------------------------------------------------------------
    # Cache
    # ------------------------------------------------------------------
    def _cached(self, query_hash: str) -> GeocodeCache | None:
        return self.session.execute(
            select(GeocodeCache).where(GeocodeCache.query_hash == query_hash)
        ).scalar_one_or_none()

    def _store(
        self, *, query: str, query_hash: str, outcome: GeocodeOutcome
    ) -> GeocodeCache:
        now = utc_now()
        row = GeocodeCache(
            query_hash=query_hash,
            normalized_query=query[:512],
            status=outcome.status.value,
            latitude=outcome.latitude,
            longitude=outcome.longitude,
            source=outcome.source,
            confidence=outcome.confidence,
            last_used_at=now,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def geocode_query(self, query: str, *, use_cache: bool = True) -> GeocodeResult:
        """Geocode an already-built normalized query string (never a patient address)."""
        normalized = (query or "").strip()
        if not normalized:
            # Nothing to geocode. This is not a failure of the provider; the
            # location simply carries no address text.
            return GeocodeResult(
                status=GeocodeStatus.UNAVAILABLE,
                source=self.geocoder.name,
                error="No address text available to geocode.",
            )

        query_hash = geocode_query_hash(normalized)
        if use_cache and self.settings.geocoding_cache_enabled:
            cached = self._cached(query_hash)
            if cached is not None:
                cached.last_used_at = utc_now()
                self.session.flush()
                return GeocodeResult(
                    status=GeocodeStatus(cached.status),
                    latitude=cached.latitude,
                    longitude=cached.longitude,
                    source=cached.source,
                    confidence=cached.confidence,
                    query=normalized,
                    from_cache=True,
                )

        outcome = self.geocoder.geocode(normalized)
        if self.settings.geocoding_cache_enabled:
            self._store(query=normalized, query_hash=query_hash, outcome=outcome)
        return GeocodeResult(
            status=outcome.status,
            latitude=outcome.latitude,
            longitude=outcome.longitude,
            source=outcome.source,
            confidence=outcome.confidence,
            query=normalized,
            from_cache=False,
            error=outcome.error,
        )

    # ------------------------------------------------------------------
    # Site application
    # ------------------------------------------------------------------
    def geocode_location(
        self, location: TrialLocation, *, force: bool = False
    ) -> GeocodeResult:
        """Geocode one site's address and record the outcome on the row.

        When the address is unchanged since the last successful geocode the
        stored coordinates are kept and the provider is not contacted again. If
        the address is empty or cannot be resolved the existing coordinates are
        left untouched (never replaced with a guess) and ``geocode_status``
        records why.
        """
        query = build_geocode_query(
            facility_name=location.facility_name,
            address_lines=location.address_lines,
            city=location.city,
            state=location.state,
            postal_code=location.postal_code,
            country=location.country,
        )
        if (
            not force
            and location.geocode_status == GeocodeStatus.OK.value
            and location.geocode_query == query
            and location.latitude is not None
        ):
            return GeocodeResult(
                status=GeocodeStatus.OK,
                latitude=location.latitude,
                longitude=location.longitude,
                source=location.geocode_source,
                confidence=location.geocode_confidence,
                query=query,
                from_cache=True,
            )

        result = self.geocode_query(query)
        now = utc_now()
        location.geocode_status = result.status.value
        location.geocode_query = (result.query or query)[:512] or None
        location.geocoded_at = now
        location.geocode_source = result.source
        location.geocode_confidence = result.confidence
        if result.status == GeocodeStatus.OK and result.latitude is not None:
            location.latitude = result.latitude
            location.longitude = result.longitude
        # On failure/unavailability the pre-existing coordinates (if any) are
        # preserved — they are never cleared or replaced with an invented value.
        self.session.flush()
        return GeocodeResult(
            status=result.status,
            latitude=location.latitude,
            longitude=location.longitude,
            source=result.source,
            confidence=result.confidence,
            query=result.query,
            from_cache=result.from_cache,
            applied=True,
            error=result.error,
        )


__all__ = [
    "GeocodeOutcome",
    "GeocodeResult",
    "Geocoder",
    "GeocodingService",
    "NominatimGeocoder",
    "NullGeocoder",
    "get_geocoder",
]
