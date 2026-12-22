"""SQLAlchemy ORM models for normalized clinical trials and locations."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, generate_uuid, utc_now
from app.models.enums import (
    GeocodeStatus,
    HospitalAvailabilityStatus,
    RecruitmentStatus,
    SiteVerificationStatus,
)

if TYPE_CHECKING:
    from app.models.semantic_index import TrialIndexRecord
    from app.models.trial_intelligence import (
        TrialChangeHistory,
        TrialSiteVerification,
        TrialSource,
    )


class Trial(Base, TimestampMixin):
    """Normalized clinical trial record preserving full source attribution."""

    __tablename__ = "trials"
    __table_args__ = (
        UniqueConstraint("registry_source", "registry_id", name="uq_trials_source_registry_id"),
        Index("ix_trials_registry_id", "registry_id"),
        Index("ix_trials_recruitment_status", "recruitment_status"),
        Index("ix_trials_study_phase", "study_phase"),
        Index("ix_trials_last_update_post_date", "registry_last_updated_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    registry_source: Mapped[str] = mapped_column(String(50), nullable=False)
    registry_id: Mapped[str] = mapped_column(String(64), nullable=False)
    secondary_ids: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )

    brief_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    official_title: Mapped[str] = mapped_column(Text, nullable=False)
    brief_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    detailed_description: Mapped[str | None] = mapped_column(Text, nullable=True)

    conditions: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    interventions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )

    study_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    study_phase: Mapped[str | None] = mapped_column(String(64), nullable=True)
    phases: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)

    recruitment_status: Mapped[str] = mapped_column(
        String(40), default=RecruitmentStatus.UNKNOWN.value, nullable=False
    )
    raw_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    why_stopped: Mapped[str | None] = mapped_column(Text, nullable=True)

    eligibility_criteria_raw: Mapped[str | None] = mapped_column(Text, nullable=True)
    inclusion_criteria: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    exclusion_criteria: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    sex: Mapped[str | None] = mapped_column(String(32), nullable=True)
    minimum_age: Mapped[str | None] = mapped_column(String(32), nullable=True)
    maximum_age: Mapped[str | None] = mapped_column(String(32), nullable=True)
    healthy_volunteers: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    std_ages: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)

    enrollment_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    enrollment_type: Mapped[str | None] = mapped_column(String(32), nullable=True)

    lead_sponsor_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    lead_sponsor_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    collaborators: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    central_contacts: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    overall_officials: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )

    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    start_date_raw: Mapped[str | None] = mapped_column(String(32), nullable=True)
    start_date_type: Mapped[str | None] = mapped_column(String(32), nullable=True)

    primary_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    primary_completion_date_raw: Mapped[str | None] = mapped_column(String(32), nullable=True)
    primary_completion_date_type: Mapped[str | None] = mapped_column(String(32), nullable=True)

    completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completion_date_raw: Mapped[str | None] = mapped_column(String(32), nullable=True)
    completion_date_type: Mapped[str | None] = mapped_column(String(32), nullable=True)

    registry_first_posted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    registry_last_updated_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    registry_last_updated_raw: Mapped[str | None] = mapped_column(String(32), nullable=True)
    registry_status_verified_date: Mapped[str | None] = mapped_column(String(32), nullable=True)

    has_results: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    registry_url: Mapped[str] = mapped_column(String(512), nullable=False)

    last_fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    # Set only when a record's substantive content is actually inserted/updated,
    # so it is a truthful "last successful ingestion" timestamp (distinct from
    # last_fetched_at, which advances on every check, even when unchanged).
    last_ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    locations: Mapped[list[TrialLocation]] = relationship(
        back_populates="trial",
        cascade="all, delete-orphan",
        order_by="TrialLocation.country, TrialLocation.city, TrialLocation.facility_name",
    )
    status_history: Mapped[list[TrialStatusHistory]] = relationship(
        back_populates="trial",
        cascade="all, delete-orphan",
        order_by="TrialStatusHistory.changed_at.desc()",
    )
    sources: Mapped[list[TrialSource]] = relationship(
        back_populates="trial",
        cascade="all, delete-orphan",
        order_by="TrialSource.is_primary.desc(), TrialSource.registry_code",
    )
    change_history: Mapped[list[TrialChangeHistory]] = relationship(
        back_populates="trial",
        cascade="all, delete-orphan",
        order_by="TrialChangeHistory.detected_at.desc()",
    )
    site_verifications: Mapped[list[TrialSiteVerification]] = relationship(
        back_populates="trial",
        cascade="all, delete-orphan",
        order_by="TrialSiteVerification.verified_at.desc()",
    )
    index_records: Mapped[list[TrialIndexRecord]] = relationship(
        back_populates="trial",
        cascade="all, delete-orphan",
    )


class TrialLocation(Base, TimestampMixin):
    """Hospital / research site (research centre) for a clinical trial.

    A site row is the *site-level* record for one trial. Site-level recruitment
    status is stored separately (``registry_site_status``) and MUST NOT be
    inferred from the trial's overall recruitment status. Likewise, the site
    verification status describes how well the site record itself has been
    verified — it is never a participant-availability signal.
    """

    __tablename__ = "trial_locations"
    __table_args__ = (
        # Prevent duplicate sites within a trial: two registry entries that
        # normalize to the same centre/address collapse to one row.
        UniqueConstraint("trial_id", "site_key", name="uq_trial_location_site_key"),
        Index("ix_trial_locations_trial_id", "trial_id"),
        Index("ix_trial_locations_country", "country"),
        Index("ix_trial_locations_city", "city"),
        Index("ix_trial_locations_state", "state"),
        Index("ix_trial_locations_hospital_availability", "hospital_availability_status"),
        Index("ix_trial_locations_verification_status", "verification_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    # Stable identifier of the site within its trial, derived from normalized
    # location information (name + address + city + state + country + postal).
    # Used to de-duplicate registry entries that describe the same centre. Rows
    # created outside ingestion may leave it NULL; the unique constraint treats
    # NULLs as distinct, so ingestion is responsible for populating it.
    site_key: Mapped[str | None] = mapped_column(String(64), nullable=True, default=None)
    facility_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # Street address lines where the registry publicly provides them.
    address_lines: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    city: Mapped[str | None] = mapped_column(String(160), nullable=True)
    state: Mapped[str | None] = mapped_column(String(160), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    country: Mapped[str | None] = mapped_column(String(160), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Registry provenance for the site record (denormalized for API convenience).
    registry_source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    registry_last_updated_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Site-level status as reported by the registry (may be absent).
    registry_site_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Actual hospital-level participant availability — MUST remain UNVERIFIED
    # unless confirmed through an authorised source.
    hospital_availability_status: Mapped[str] = mapped_column(
        String(32),
        default=HospitalAvailabilityStatus.UNVERIFIED.value,
        nullable=False,
    )
    availability_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Site-record verification (how trustworthy the *record* is). Distinct from
    # hospital_availability_status (whether the site has open places).
    verification_status: Mapped[str] = mapped_column(
        String(32),
        default=SiteVerificationStatus.UNVERIFIED.value,
        nullable=False,
    )
    verification_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_source: Mapped[str | None] = mapped_column(String(512), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Geocoding provenance. Coordinates are NEVER invented; when an address
    # cannot be geocoded the address is preserved and geocode_status records why.
    geocode_status: Mapped[str] = mapped_column(
        String(20), default=GeocodeStatus.PENDING.value, nullable=False
    )
    geocode_source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    geocoded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # The normalized address string that was geocoded, so an unchanged address is
    # never geocoded twice.
    geocode_query: Mapped[str | None] = mapped_column(String(512), nullable=True)
    geocode_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    contacts: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)

    trial: Mapped[Trial] = relationship(back_populates="locations")


class TrialStatusHistory(Base):
    """Immutable audit trail of trial recruitment status changes."""

    __tablename__ = "trial_status_history"
    __table_args__ = (
        Index("ix_trial_status_history_trial_id", "trial_id"),
        Index("ix_trial_status_history_changed_at", "changed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    registry_last_updated_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    sync_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sync_runs.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    trial: Mapped[Trial] = relationship(back_populates="status_history")
