"""Normalization helpers for research-centre (site) records.

Two concerns live here:

* **De-duplication** — ``normalize_location_key`` collapses the location fields a
  registry entry provides into a stable, deterministic key. Two registry entries
  that describe the same centre collapse to the same key so the unique
  ``(trial_id, site_key)`` constraint prevents duplicate sites.
* **Address handling** — ``format_address`` and ``build_geocode_query`` produce a
  human-readable address and the normalized query used by the geocoding cache.
  Addresses are preserved verbatim elsewhere; normalization only affects the
  derived key/query, never the stored source address.
"""

from __future__ import annotations

import hashlib
import re

_WHITESPACE_RE = re.compile(r"\s+")
# Characters that carry no distinguishing meaning when comparing addresses.
_PUNCTUATION_RE = re.compile(r"[.,;:#/\\()\[\]{}'\"`~^*]+")


def normalize_text(value: object) -> str:
    """Lowercase, strip and collapse whitespace/punctuation for comparison."""
    if value is None:
        return ""
    text = str(value).strip().lower()
    if not text:
        return ""
    text = _PUNCTUATION_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalize_region(value: object) -> str:
    """Normalize a city/state/country label for de-duplication."""
    return normalize_text(value)


def normalize_location_key(
    *,
    facility_name: object,
    address_lines: object = None,
    city: object = None,
    state: object = None,
    postal_code: object = None,
    country: object = None,
) -> str:
    """Return a stable 40-char key uniquely identifying a site within a trial.

    The key is derived from normalized location information so that registry
    entries that only differ by formatting collapse to one site row. When every
    field is empty the key still resolves deterministically (to a hash of an
    empty string) rather than raising.
    """
    parts: list[str] = [normalize_text(facility_name)]
    if isinstance(address_lines, (list, tuple)):
        joined = " ".join(str(line) for line in address_lines)
    else:
        joined = str(address_lines or "")
    parts.append(normalize_text(joined))
    parts.append(normalize_region(city))
    parts.append(normalize_region(state))
    parts.append(normalize_region(postal_code))
    parts.append(normalize_region(country))
    basis = "|".join(parts)
    return hashlib.sha1(basis.encode("utf-8")).hexdigest()[:40]


def format_address(
    *,
    facility_name: object = None,
    address_lines: object = None,
    city: object = None,
    state: object = None,
    postal_code: object = None,
    country: object = None,
) -> str:
    """Return a single-line, human-readable address (empty when nothing known)."""
    segments: list[str] = []
    if facility_name:
        segments.append(str(facility_name).strip())
    if isinstance(address_lines, (list, tuple)):
        segments.extend(str(line).strip() for line in address_lines if str(line).strip())
    locality_parts: list[str] = []
    if city:
        locality_parts.append(str(city).strip())
    if state:
        locality_parts.append(str(state).strip())
    if postal_code:
        locality_parts.append(str(postal_code).strip())
    if locality_parts:
        segments.append(", ".join(locality_parts))
    if country:
        segments.append(str(country).strip())
    return ", ".join(part for part in segments if part)


def build_geocode_query(
    *,
    facility_name: object = None,
    address_lines: object = None,
    city: object = None,
    state: object = None,
    postal_code: object = None,
    country: object = None,
) -> str:
    """Return the normalized query string used for geocoding and its cache key.

    Returns an empty string when the location carries no usable address text —
    the caller must not attempt to geocode (and thereby must not invent) a
    location from nothing.
    """
    return normalize_text(
        format_address(
            facility_name=facility_name,
            address_lines=address_lines,
            city=city,
            state=state,
            postal_code=postal_code,
            country=country,
        )
    )


def geocode_query_hash(query: str) -> str:
    """Return the SHA-1 cache key for a normalized geocode query string."""
    return hashlib.sha1(query.encode("utf-8")).hexdigest()


__all__ = [
    "build_geocode_query",
    "format_address",
    "geocode_query_hash",
    "normalize_location_key",
    "normalize_region",
    "normalize_text",
]
