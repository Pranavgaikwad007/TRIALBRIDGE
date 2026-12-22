"""Dependency-free geographic helpers for geolocation-aware discovery.

All distances are returned in **kilometres**. The module implements the
Haversine great-circle distance formula, which is accurate to well within the
precision relevant for research-centre discovery and avoids requiring a
PostgreSQL/PostGIS extension so the same code runs in SQLite-based tests.

Design rules:

* Coordinates are validated before use; out-of-range values raise ``ValueError``
  rather than being silently clamped.
* A missing/invalid coordinate is represented as ``None`` — the caller must never
  substitute an invented coordinate.
* The server's own (IP-derived) location is never used as a stand-in for an
  explicit user-supplied location.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Mean Earth radius (IUGG) in kilometres.
EARTH_RADIUS_KM = 6371.0088
KM_PER_MILE = 1.609344


class InvalidCoordinateError(ValueError):
    """Raised when a latitude/longitude pair is out of range or non-finite."""


@dataclass(frozen=True)
class Point:
    """A validated WGS84 latitude/longitude pair."""

    latitude: float
    longitude: float


def is_valid_latitude(value: object) -> bool:
    """Return True when ``value`` is a finite latitude in [-90, 90]."""
    return _is_valid_axis(value, limit=90.0)


def is_valid_longitude(value: object) -> bool:
    """Return True when ``value`` is a finite longitude in [-180, 180]."""
    return _is_valid_axis(value, limit=180.0)


def _is_valid_axis(value: object, *, limit: float) -> bool:
    if value is None or isinstance(value, bool):
        return False
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    if math.isnan(number) or math.isinf(number):
        return False
    return -limit <= number <= limit


def is_valid_coordinates(latitude: object, longitude: object) -> bool:
    """Return True when both axes form a usable coordinate pair."""
    return is_valid_latitude(latitude) and is_valid_longitude(longitude)


def validate_coordinates(latitude: float, longitude: float) -> Point:
    """Validate and normalise a coordinate pair, raising on invalid input."""
    if not is_valid_latitude(latitude):
        raise InvalidCoordinateError(
            f"Latitude {latitude!r} is out of range; expected a value in [-90, 90]."
        )
    if not is_valid_longitude(longitude):
        raise InvalidCoordinateError(
            f"Longitude {longitude!r} is out of range; expected a value in [-180, 180]."
        )
    return Point(float(latitude), float(longitude))


def haversine_km(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    """Great-circle distance between two coordinates, in kilometres.

    The inputs must be valid coordinates; callers should validate first via
    :func:`is_valid_coordinates` when the origin is untrusted input.
    """
    point_a = validate_coordinates(latitude_a, longitude_a)
    point_b = validate_coordinates(latitude_b, longitude_b)
    phi_a = math.radians(point_a.latitude)
    phi_b = math.radians(point_b.latitude)
    delta_phi = math.radians(point_b.latitude - point_a.latitude)
    delta_lambda = math.radians(point_b.longitude - point_a.longitude)
    sin_half_phi = math.sin(delta_phi / 2.0)
    sin_half_lambda = math.sin(delta_lambda / 2.0)
    a = (
        sin_half_phi * sin_half_phi
        + math.cos(phi_a) * math.cos(phi_b) * sin_half_lambda * sin_half_lambda
    )
    c = 2.0 * math.asin(min(1.0, math.sqrt(a)))
    return EARTH_RADIUS_KM * c


def bounding_box(
    latitude: float, longitude: float, radius_km: float
) -> tuple[float, float, float, float]:
    """Return ``(min_lat, max_lat, min_lon, max_lon)`` for a radius pre-filter.

    Used as a cheap, index-friendly SQL pre-filter before the exact Haversine
    distance is computed in Python. The box always fully contains the circle.
    """
    point = validate_coordinates(latitude, longitude)
    if radius_km < 0:
        raise ValueError("radius_km must be non-negative.")
    lat_delta = math.degrees(radius_km / EARTH_RADIUS_KM)
    min_lat = max(-90.0, point.latitude - lat_delta)
    max_lat = min(90.0, point.latitude + lat_delta)
    # Guard against the cosine collapsing near the poles.
    cos_lat = math.cos(math.radians(point.latitude))
    if abs(cos_lat) < 1e-12:
        return min_lat, max_lat, -180.0, 180.0
    lon_delta = math.degrees(radius_km / (EARTH_RADIUS_KM * cos_lat))
    if lon_delta >= 180.0:
        return min_lat, max_lat, -180.0, 180.0
    min_lon = point.longitude - lon_delta
    max_lon = point.longitude + lon_delta
    # Handle antimeridian crossing by widening to the full range (still correct,
    # only less selective).
    if min_lon < -180.0 or max_lon > 180.0:
        return min_lat, max_lat, -180.0, 180.0
    return min_lat, max_lat, min_lon, max_lon


def clamp_radius_km(radius_km: float | None, *, default: float, maximum: float) -> float:
    """Clamp a requested search radius into ``[0, maximum]`` in kilometres."""
    if radius_km is None:
        return float(default)
    if radius_km < 0:
        raise ValueError("radius_km must be non-negative.")
    return min(float(radius_km), float(maximum))


def miles_to_km(miles: float) -> float:
    """Convert a distance in statute miles to kilometres."""
    return float(miles) * KM_PER_MILE


__all__ = [
    "EARTH_RADIUS_KM",
    "KM_PER_MILE",
    "InvalidCoordinateError",
    "Point",
    "bounding_box",
    "clamp_radius_km",
    "haversine_km",
    "is_valid_coordinates",
    "is_valid_latitude",
    "is_valid_longitude",
    "miles_to_km",
    "validate_coordinates",
]
