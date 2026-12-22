"""Tests for geospatial helpers and research-site address normalization.

Covers coordinate validation, the Haversine distance calculation, the bounding
box used as a SQL pre-filter, radius clamping, unit conversion, and the
deterministic normalization used to de-duplicate sites and key the geocoding
cache.

All values are synthetic. Every fixture coordinate is a real-world landmark used
only to check arithmetic — none of it is stored as a research site.
"""

from __future__ import annotations

import math

import pytest
from app.services.geo import (
    EARTH_RADIUS_KM,
    KM_PER_MILE,
    InvalidCoordinateError,
    Point,
    bounding_box,
    clamp_radius_km,
    haversine_km,
    is_valid_coordinates,
    is_valid_latitude,
    is_valid_longitude,
    miles_to_km,
    validate_coordinates,
)
from app.services.site_normalization import (
    build_geocode_query,
    format_address,
    geocode_query_hash,
    normalize_location_key,
    normalize_region,
    normalize_text,
)

# ----------------------------------------------------------------------
# Coordinate validation
# ----------------------------------------------------------------------
def test_is_valid_latitude_accepts_boundaries_and_rejects_out_of_range() -> None:
    assert is_valid_latitude(0)
    assert is_valid_latitude(-90)
    assert is_valid_latitude(90)
    assert is_valid_latitude(19.076)
    assert not is_valid_latitude(90.0001)
    assert not is_valid_latitude(-90.0001)


def test_is_valid_longitude_accepts_boundaries_and_rejects_out_of_range() -> None:
    assert is_valid_longitude(-180)
    assert is_valid_longitude(180)
    assert is_valid_longitude(72.8777)
    assert not is_valid_longitude(180.0001)
    assert not is_valid_longitude(-180.0001)


def test_validators_reject_non_finite_and_non_numeric_values() -> None:
    for bad in (None, float("nan"), float("inf"), float("-inf"), "abc", True, False):
        assert not is_valid_latitude(bad), bad
        assert not is_valid_longitude(bad), bad
    assert not is_valid_coordinates(19.0, None)
    assert not is_valid_coordinates(91.0, 10.0)
    assert is_valid_coordinates(19.0, 72.0)


def test_validate_coordinates_returns_point_and_raises_on_invalid() -> None:
    point = validate_coordinates(19.076, 72.8777)
    assert isinstance(point, Point)
    assert point.latitude == pytest.approx(19.076)
    assert point.longitude == pytest.approx(72.8777)

    with pytest.raises(InvalidCoordinateError):
        validate_coordinates(120.0, 10.0)
    with pytest.raises(InvalidCoordinateError):
        validate_coordinates(10.0, 200.0)
    with pytest.raises(InvalidCoordinateError):
        validate_coordinates(float("nan"), 10.0)


# ----------------------------------------------------------------------
# Haversine distance
# ----------------------------------------------------------------------
def test_haversine_zero_for_identical_points() -> None:
    assert haversine_km(19.076, 72.8777, 19.076, 72.8777) == pytest.approx(0.0, abs=1e-9)


def test_haversine_one_degree_of_longitude_on_equator() -> None:
    # One degree of arc on the equator is R * (pi / 180) kilometres.
    expected = EARTH_RADIUS_KM * math.radians(1.0)
    assert haversine_km(0.0, 0.0, 0.0, 1.0) == pytest.approx(expected, rel=1e-6)


def test_haversine_is_symmetric_and_plausible_for_city_pair() -> None:
    mumbai = (19.076, 72.8777)
    boston = (42.3601, -71.0589)
    forward = haversine_km(*mumbai, *boston)
    backward = haversine_km(*boston, *mumbai)
    assert forward == pytest.approx(backward, rel=1e-9)
    # Mumbai <-> Boston is roughly 12,000 km; assert a generous plausible band.
    assert 11_000.0 < forward < 13_000.0


def test_haversine_rejects_invalid_coordinates() -> None:
    with pytest.raises(InvalidCoordinateError):
        haversine_km(0.0, 0.0, 100.0, 0.0)


def test_miles_to_km_conversion() -> None:
    assert miles_to_km(1.0) == pytest.approx(KM_PER_MILE)
    assert miles_to_km(10.0) == pytest.approx(16.09344)


# ----------------------------------------------------------------------
# Bounding box
# ----------------------------------------------------------------------
def test_bounding_box_contains_the_circle_and_clamps_latitude() -> None:
    min_lat, max_lat, min_lon, max_lon = bounding_box(0.0, 0.0, 100.0)
    assert min_lat < 0.0 < max_lat
    assert min_lon < 0.0 < max_lon
    # A point due north at the radius must fall inside the latitude band.
    assert max_lat >= math.degrees(100.0 / EARTH_RADIUS_KM)

    # Near the pole the box must not exceed the valid latitude range.
    min_lat, max_lat, _, _ = bounding_box(89.9, 10.0, 500.0)
    assert -90.0 <= min_lat <= max_lat <= 90.0


def test_bounding_box_handles_antimeridian_by_widening() -> None:
    _, _, min_lon, max_lon = bounding_box(0.0, 179.5, 200.0)
    assert min_lon == -180.0
    assert max_lon == 180.0


def test_bounding_box_rejects_negative_radius() -> None:
    with pytest.raises(ValueError):
        bounding_box(0.0, 0.0, -1.0)


# ----------------------------------------------------------------------
# Radius clamping
# ----------------------------------------------------------------------
def test_clamp_radius_uses_default_when_missing() -> None:
    assert clamp_radius_km(None, default=50.0, maximum=500.0) == 50.0


def test_clamp_radius_caps_at_maximum() -> None:
    assert clamp_radius_km(1_000.0, default=50.0, maximum=500.0) == 500.0
    assert clamp_radius_km(120.0, default=50.0, maximum=500.0) == 120.0


def test_clamp_radius_rejects_negative() -> None:
    with pytest.raises(ValueError):
        clamp_radius_km(-5.0, default=50.0, maximum=500.0)


# ----------------------------------------------------------------------
# Address normalization
# ----------------------------------------------------------------------
def test_normalize_text_collapses_case_whitespace_and_punctuation() -> None:
    assert normalize_text("  Mock   General Hospital,  Mumbai. ") == "mock general hospital mumbai"
    assert normalize_text(None) == ""
    assert normalize_text("") == ""
    assert normalize_region("New Delhi") == "new delhi"


def test_location_key_is_deterministic_and_formatting_insensitive() -> None:
    key_a = normalize_location_key(
        facility_name="Mock General Hospital",
        city="Mumbai",
        state="Maharashtra",
        country="India",
    )
    key_b = normalize_location_key(
        facility_name="  mock   general hospital ",
        city="MUMBAI.",
        state="Maharashtra",
        country="India",
    )
    assert key_a == key_b
    assert len(key_a) == 40
    int(key_a, 16)  # must be a valid hex digest


def test_location_key_differs_for_different_centres() -> None:
    key_a = normalize_location_key(facility_name="Hospital A", city="Mumbai", country="India")
    key_b = normalize_location_key(facility_name="Hospital B", city="Mumbai", country="India")
    key_c = normalize_location_key(facility_name="Hospital A", city="Pune", country="India")
    assert key_a != key_b
    assert key_a != key_c


def test_location_key_is_stable_when_everything_is_empty() -> None:
    empty = normalize_location_key(facility_name=None)
    assert empty == normalize_location_key(facility_name=None, city=None, country=None)


def test_format_address_assembles_and_omits_missing_parts() -> None:
    formatted = format_address(
        facility_name="Mock General Hospital",
        address_lines=["12 Example Road"],
        city="Mumbai",
        state="Maharashtra",
        postal_code="400001",
        country="India",
    )
    assert formatted == (
        "Mock General Hospital, 12 Example Road, Mumbai, Maharashtra, 400001, India"
    )
    assert format_address(facility_name="Only Name") == "Only Name"
    assert format_address() == ""


def test_build_geocode_query_normalizes_and_empties_when_blank() -> None:
    query = build_geocode_query(facility_name="Mock Hospital", city="Mumbai", country="India")
    assert query == "mock hospital mumbai india"
    # Nothing to geocode: the caller must not contact a provider.
    assert build_geocode_query() == ""
    assert build_geocode_query(facility_name="   ") == ""


def test_geocode_query_hash_is_stable_and_differs_by_value() -> None:
    first = geocode_query_hash("mock hospital mumbai india")
    second = geocode_query_hash("mock hospital mumbai india")
    other = geocode_query_hash("mock hospital pune india")
    assert first == second
    assert first != other
    assert len(first) == 40
