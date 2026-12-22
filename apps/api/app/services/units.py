"""Unit normalization and safe comparison for clinical measurements.

Eligibility criteria frequently express numeric thresholds with units (for
example ``hemoglobin >= 9 g/dL``). Comparing a patient value to a criterion
value is only meaningful when the two units denote the *same physical
quantity*: TrialBridge never compares incompatible units, and it never guesses
a unit that was not supplied.

The module is deliberately small and dependency-free. Recognised units are
mapped to a canonical token within a *kind* (mass concentration, count
concentration, time, fraction, ...). Values convert between units of the same
kind via a per-kind base unit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ----------------------------------------------------------------------
# Canonical units: canonical token -> (kind, factor to that kind's base unit)
# ----------------------------------------------------------------------
MASS_CONCENTRATION = "mass_concentration"  # base g/L
COUNT_CONCENTRATION = "count_concentration"  # base /uL
TIME = "time"  # base day
FRACTION = "fraction"  # base ratio
ACTIVITY = "activity"  # base U/L
MASS = "mass"  # base g
VOLUME = "volume"  # base L
LENGTH = "length"  # base cm

_CANONICAL: dict[str, tuple[str, float]] = {
    # Mass concentration (base g/L)
    "g/L": (MASS_CONCENTRATION, 1.0),
    "mg/dL": (MASS_CONCENTRATION, 0.01),
    "mg/L": (MASS_CONCENTRATION, 0.001),
    "ug/mL": (MASS_CONCENTRATION, 0.001),
    "ug/L": (MASS_CONCENTRATION, 1e-6),
    "ng/mL": (MASS_CONCENTRATION, 1e-6),
    "ng/dL": (MASS_CONCENTRATION, 1e-8),
    "pg/mL": (MASS_CONCENTRATION, 1e-9),
    "g/dL": (MASS_CONCENTRATION, 10.0),
    "g/mL": (MASS_CONCENTRATION, 1000.0),
    # Count concentration (base /uL)
    "/uL": (COUNT_CONCENTRATION, 1.0),
    "10^3/uL": (COUNT_CONCENTRATION, 1000.0),
    "10^9/L": (COUNT_CONCENTRATION, 1000.0),
    "10^6/L": (COUNT_CONCENTRATION, 1.0),
    "/L": (COUNT_CONCENTRATION, 1e-6),
    # Time (base day)
    "s": (TIME, 1.0 / 86400.0),
    "min": (TIME, 1.0 / 1440.0),
    "h": (TIME, 1.0 / 24.0),
    "d": (TIME, 1.0),
    "wk": (TIME, 7.0),
    "mo": (TIME, 30.4375),
    "yr": (TIME, 365.25),
    # Fraction (base ratio)
    "ratio": (FRACTION, 1.0),
    "%": (FRACTION, 0.01),
    # Enzyme activity (base U/L)
    "U/L": (ACTIVITY, 1.0),
    # Mass (base g)
    "g": (MASS, 1.0),
    "mg": (MASS, 1e-3),
    "ug": (MASS, 1e-6),
    "ng": (MASS, 1e-9),
    "kg": (MASS, 1000.0),
    # Volume (base L)
    "L": (VOLUME, 1.0),
    "mL": (VOLUME, 1e-3),
    "dL": (VOLUME, 0.1),
    "uL": (VOLUME, 1e-6),
    # Length (base cm)
    "cm": (LENGTH, 1.0),
    "mm": (LENGTH, 0.1),
    "m": (LENGTH, 100.0),
}

# Alias (already lower-cased, ASCII normalized) -> canonical token.
_ALIASES: dict[str, str] = {
    "g/l": "g/L",
    "mg/dl": "mg/dL",
    "mg/l": "mg/L",
    "ug/ml": "ug/mL",
    "mcg/ml": "ug/mL",
    "ug/l": "ug/L",
    "mcg/l": "ug/L",
    "ng/ml": "ng/mL",
    "ng/dl": "ng/dL",
    "pg/ml": "pg/mL",
    "g/dl": "g/dL",
    "g/ml": "g/mL",
    "/ul": "/uL",
    "cells/ul": "/uL",
    "/mm3": "/uL",
    "cells/mm3": "/uL",
    "10^3/ul": "10^3/uL",
    "k/ul": "10^3/uL",
    "10*3/ul": "10^3/uL",
    "10^3/mm3": "10^3/uL",
    "10^9/l": "10^9/L",
    "x10^9/l": "10^9/L",
    "10*9/l": "10^9/L",
    "10^6/l": "10^6/L",
    "10*6/l": "10^6/L",
    "/l": "/L",
    "s": "s",
    "sec": "s",
    "secs": "s",
    "second": "s",
    "seconds": "s",
    "min": "min",
    "mins": "min",
    "minute": "min",
    "minutes": "min",
    "h": "h",
    "hr": "h",
    "hrs": "h",
    "hour": "h",
    "hours": "h",
    "d": "d",
    "day": "d",
    "days": "d",
    "wk": "wk",
    "wks": "wk",
    "week": "wk",
    "weeks": "wk",
    "mo": "mo",
    "mos": "mo",
    "month": "mo",
    "months": "mo",
    "yr": "yr",
    "yrs": "yr",
    "year": "yr",
    "years": "yr",
    "ratio": "ratio",
    "fraction": "ratio",
    "%": "%",
    "percent": "%",
    "percentage": "%",
    "u/l": "U/L",
    "iu/l": "U/L",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "mg": "mg",
    "milligram": "mg",
    "milligrams": "mg",
    "ug": "ug",
    "mcg": "ug",
    "microgram": "ug",
    "ng": "ng",
    "nanogram": "ng",
    "kg": "kg",
    "l": "L",
    "liter": "L",
    "litre": "L",
    "ml": "mL",
    "dl": "dL",
    "ul": "uL",
    "cm": "cm",
    "mm": "mm",
    "m": "m",
}

_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class UnitInfo:
    """Normalized description of a unit token."""

    raw: str
    canonical: str | None
    kind: str | None

    @property
    def recognized(self) -> bool:
        return self.canonical is not None


def _normalize_token(unit: str) -> str:
    text = unit.strip()
    text = text.replace("\u00b5", "u").replace("\u03bc", "u")  # micro sign / mu
    text = text.replace("\u00d7", "x").replace("\u22c5", ".")
    text = text.lower()
    text = _WHITESPACE_RE.sub("", text)
    text = text.replace("per", "/")
    return text


def normalize_unit(unit: str | None) -> str | None:
    """Return the canonical token for ``unit`` or ``None`` when unrecognized."""
    if not unit or not unit.strip():
        return None
    return _ALIASES.get(_normalize_token(unit))


def unit_info(unit: str | None) -> UnitInfo:
    """Return a :class:`UnitInfo` for ``unit`` (never raises)."""
    raw = (unit or "").strip()
    canonical = normalize_unit(raw)
    kind = _CANONICAL[canonical][0] if canonical else None
    return UnitInfo(raw=raw, canonical=canonical, kind=kind)


def unit_kind(unit: str | None) -> str | None:
    """Return the physical kind of ``unit`` (or ``None`` when unrecognized)."""
    return unit_info(unit).kind


def units_compatible(from_unit: str | None, to_unit: str | None) -> bool:
    """Whether two units denote the same physical quantity and can be compared."""
    a = unit_info(from_unit)
    b = unit_info(to_unit)
    if a.canonical is None or b.canonical is None:
        return False
    return a.kind == b.kind


def convert_value(value: float, from_unit: str | None, to_unit: str | None) -> float | None:
    """Convert ``value`` between compatible units.

    Returns ``None`` when either unit is unrecognized or the units describe
    different physical quantities (TrialBridge never compares incompatible
    units). Returns ``value`` unchanged when the canonical units are identical.
    """
    a = unit_info(from_unit)
    b = unit_info(to_unit)
    if a.canonical is None or b.canonical is None or a.kind != b.kind:
        return None
    if a.canonical == b.canonical:
        return value
    from_factor = _CANONICAL[a.canonical][1]
    to_factor = _CANONICAL[b.canonical][1]
    return value * from_factor / to_factor


def to_base(value: float, unit: str | None) -> float | None:
    """Convert ``value`` to its kind's base unit, or ``None`` when unrecognized."""
    info = unit_info(unit)
    if info.canonical is None:
        return None
    return value * _CANONICAL[info.canonical][1]


__all__ = [
    "ACTIVITY",
    "COUNT_CONCENTRATION",
    "FRACTION",
    "LENGTH",
    "MASS",
    "MASS_CONCENTRATION",
    "TIME",
    "VOLUME",
    "UnitInfo",
    "convert_value",
    "normalize_unit",
    "to_base",
    "unit_info",
    "unit_kind",
    "units_compatible",
]
