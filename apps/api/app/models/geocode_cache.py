"""SQLAlchemy model for the shared geocoding result cache.

Geocoding is an external, rate-limited and terms-constrained operation. Every
attempt is cached by the hash of a normalized address string so an unchanged
address is never geocoded twice. Failed and unavailable lookups are cached too,
so a known-bad address does not repeatedly hit the provider.

TrialBridge NEVER invents coordinates: a cache row with ``status != OK`` stores
no coordinates and records why the lookup could not be resolved.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, generate_uuid, utc_now
from app.models.enums import GeocodeStatus


class GeocodeCache(Base, TimestampMixin):
    """Cached geocoding outcome for one normalized address string."""

    __tablename__ = "geocode_cache"
    __table_args__ = (
        Index("ix_geocode_cache_query_hash", "query_hash", unique=True),
        Index("ix_geocode_cache_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    # SHA-1 of the normalized query string; the cache key.
    query_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # The human-readable normalized address that was geocoded (never a patient
    # address — only publicly provided research-centre addresses).
    normalized_query: Mapped[str] = mapped_column(String(512), nullable=False)

    status: Mapped[str] = mapped_column(
        String(20), default=GeocodeStatus.PENDING.value, nullable=False
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Provider that produced the result (e.g. "nominatim"). Recorded so a result
    # can be trusted/audited per its provider's terms.
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
