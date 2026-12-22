"""ORM models for multi-registry provenance, change history, and site verification."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, generate_uuid, utc_now
from app.models.enums import HospitalAvailabilityStatus

if TYPE_CHECKING:
    from app.models.trial import Trial, TrialLocation


class TrialSource(Base, TimestampMixin):
    """A single registry registration of a trial.

    A trial may be registered in more than one registry (for example the same
    study in ClinicalTrials.gov and CTRI). Each registration is recorded here as
    its own row, keyed uniquely by `(registry_code, registry_id)`. Linking is
    always explicit — TrialBridge never auto-merges two studies into one row, so
    unrelated studies that merely look similar are never conflated.
    """

    __tablename__ = "trial_sources"
    __table_args__ = (
        UniqueConstraint("registry_code", "registry_id", name="uq_trial_sources_registry_identity"),
        Index("ix_trial_sources_trial_id", "trial_id"),
        Index("ix_trial_sources_registry_code", "registry_code"),
        Index("ix_trial_sources_registry_id", "registry_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    registry_code: Mapped[str] = mapped_column(
        String(50), ForeignKey("registry_sources.code", ondelete="CASCADE"), nullable=False
    )
    registry_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_last_updated_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    trial: Mapped[Trial] = relationship("Trial", back_populates="sources")


class TrialChangeHistory(Base):
    """Immutable, field-level audit trail of substantive trial changes.

    The ClinicalTrials.gov API reports *that* a record changed (via
    LastUpdatePostDate) but never *which field* changed or its previous value.
    TrialBridge therefore computes these diffs itself by comparing the stored
    normalized record against each freshly fetched one.
    """

    __tablename__ = "trial_change_history"
    __table_args__ = (
        Index("ix_trial_change_history_trial_id", "trial_id"),
        Index("ix_trial_change_history_field_name", "field_name"),
        Index("ix_trial_change_history_detected_at", "detected_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    sync_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sync_runs.id", ondelete="SET NULL"), nullable=True
    )
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    change_type: Mapped[str] = mapped_column(String(20), nullable=False)
    previous_value: Mapped[Any | None] = mapped_column(JSONType, nullable=True)
    new_value: Mapped[Any | None] = mapped_column(JSONType, nullable=True)
    registry_last_updated_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    trial: Mapped[Trial] = relationship("Trial", back_populates="change_history")


class TrialSiteVerification(Base):
    """Authorised hospital-level availability verification audit trail.

    Registry recruitment status is never treated as confirmation of live
    hospital slot availability. Only explicit, authorised verifications are
    recorded here, and they are preserved across routine registry syncs.
    """

    __tablename__ = "trial_site_verification"
    __table_args__ = (
        Index("ix_trial_site_verification_trial_id", "trial_id"),
        Index("ix_trial_site_verification_location_id", "trial_location_id"),
        Index("ix_trial_site_verification_verified_at", "verified_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    trial_location_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("trial_locations.id", ondelete="CASCADE"), nullable=True
    )
    previous_availability_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_availability_status: Mapped[str] = mapped_column(
        String(32),
        default=HospitalAvailabilityStatus.UNVERIFIED.value,
        nullable=False,
    )
    verification_method: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_source: Mapped[str | None] = mapped_column(String(512), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    trial: Mapped[Trial] = relationship("Trial", back_populates="site_verifications")
    trial_location: Mapped[TrialLocation | None] = relationship("TrialLocation")
