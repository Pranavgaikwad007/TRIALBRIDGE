"""ORM models for patient profiles, structured trial criteria, and evaluations.

These tables support Phase 05's explainable patient-to-trial matching. Design
rules:

- **PostgreSQL is authoritative.** Registry criteria are extracted from the
  normalized ``trials`` rows; nothing here overrides registry data.
- **Every medical fact has explicit provenance.** A patient fact never exists
  without a ``source`` and a ``recorded_at`` timestamp, and an omitted fact is
  never treated as evidence of absence.
- **Criteria provenance is preserved.** The original registry text is always
  stored alongside any structured interpretation, and a criterion that cannot be
  interpreted with confidence is preserved for human review.
- **Evaluations are versioned and repeatable.** Each run stores an immutable
  header plus per-criterion results and the evidence behind each outcome, so
  history is preserved when the patient profile changes.
- **No clinical judgement is stored.** Outcomes are information comparisons
  (MATCH / DOES_NOT_MATCH / UNKNOWN), never a diagnosis, a treatment
  recommendation, or a declaration of eligibility.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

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
    CriterionOperator,
    EvaluationStatus,
    FactConfidence,
    FactSource,
    FactStatus,
)


class PatientProfile(Base, TimestampMixin):
    """A structured patient profile.

    Only the information required to compare against published registry
    criteria is stored: age (or date of birth), sex (only when needed), a
    geographic location, and an explicit, sourced list of medical facts. No
    direct personal identifiers are required, and development fixtures must
    always be synthetic.
    """

    __tablename__ = "patient_profiles"
    __table_args__ = (
        Index("ix_patient_profiles_external_ref", "external_ref"),
        Index("ix_patient_profiles_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    # Owning user account (Phase 08). Nullable only for legacy API-key-scoped profiles.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Pseudonymous, caller-supplied reference. Never a patient name.
    external_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    # Optional human label for a synthetic/development profile. Not for real identities.
    display_label: Mapped[str | None] = mapped_column(String(200), nullable=True)

    age_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    sex: Mapped[str | None] = mapped_column(String(32), nullable=True)

    country: Mapped[str | None] = mapped_column(String(160), nullable=True)
    city: Mapped[str | None] = mapped_column(String(160), nullable=True)
    region: Mapped[str | None] = mapped_column(String(160), nullable=True)

    source: Mapped[str] = mapped_column(
        String(40), default=FactSource.SYNTHETIC.value, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Incremented whenever the factual content of the profile changes, so an
    # evaluation can record which profile version it was computed against.
    profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    facts: Mapped[list[PatientMedicalFact]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="PatientMedicalFact.fact_type, PatientMedicalFact.code",
    )
    evaluations: Mapped[list[EligibilityEvaluation]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="EligibilityEvaluation.evaluated_at.desc()",
    )


class PatientMedicalFact(Base, TimestampMixin):
    """A single recorded patient fact with explicit provenance.

    ``fact_hash`` (unique per profile) prevents the same fact being stored
    twice, so patient facts are never duplicated across evaluations.
    """

    __tablename__ = "patient_medical_facts"
    __table_args__ = (
        UniqueConstraint("patient_profile_id", "fact_hash", name="uq_patient_fact_identity"),
        Index("ix_patient_medical_facts_profile_id", "patient_profile_id"),
        Index("ix_patient_medical_facts_type", "fact_type"),
        Index("ix_patient_medical_facts_code", "code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )

    fact_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # Normalized code/term (e.g. a condition keyword or a lab analyte name).
    code: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Raw, as-recorded display text.
    display: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default=FactStatus.UNKNOWN.value, nullable=False
    )

    value_numeric: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    unit_normalized: Mapped[str | None] = mapped_column(String(40), nullable=True)

    onset_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # When the measurement/fact was observed (as opposed to when it was entered).
    measured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    source: Mapped[str] = mapped_column(String(40), nullable=False)
    source_detail: Mapped[str | None] = mapped_column(String(512), nullable=True)
    confidence: Mapped[str] = mapped_column(
        String(20), default=FactConfidence.UNKNOWN.value, nullable=False
    )
    # When the information was recorded into TrialBridge.
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    fact_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    profile: Mapped[PatientProfile] = relationship(back_populates="facts")


class TrialEligibilityCriterion(Base, TimestampMixin):
    """A structured representation of one published registry criterion.

    The original registry text is always preserved. ``criterion_id`` is stable
    within a trial (``"INC-1"``, ``"EXC-1"``...). A criterion whose extraction
    confidence falls below the configured threshold is kept with
    ``requires_review=True`` and ``category=UNPARSED`` rather than being forced
    into an incorrect structure.
    """

    __tablename__ = "trial_eligibility_criteria"
    __table_args__ = (
        UniqueConstraint(
            "trial_id", "criterion_id", name="uq_trial_eligibility_criteria_identity"
        ),
        Index("ix_trial_eligibility_criteria_trial_id", "trial_id"),
        Index("ix_trial_eligibility_criteria_category", "category"),
        Index("ix_trial_eligibility_criteria_classification", "classification"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    registry_source: Mapped[str] = mapped_column(String(50), nullable=False)
    registry_id: Mapped[str] = mapped_column(String(64), nullable=False)

    criterion_id: Mapped[str] = mapped_column(String(40), nullable=False)
    classification: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)

    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_description: Mapped[str | None] = mapped_column(Text, nullable=True)

    operator: Mapped[str] = mapped_column(
        String(32), default=CriterionOperator.UNKNOWN.value, nullable=False
    )
    value_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    unit_normalized: Mapped[str | None] = mapped_column(String(40), nullable=True)
    temporal_condition: Mapped[str | None] = mapped_column(String(200), nullable=True)
    entities: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(20), nullable=False)
    requires_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_ref: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    # Hash of the source text + classification: versioning across re-extractions.
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_version: Mapped[str] = mapped_column(String(20), nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class EligibilityEvaluation(Base, TimestampMixin):
    """Immutable header for one patient-to-trial evaluation run."""

    __tablename__ = "eligibility_evaluations"
    __table_args__ = (
        Index("ix_eligibility_evaluations_profile_id", "patient_profile_id"),
        Index("ix_eligibility_evaluations_trial_id", "trial_id"),
        Index("ix_eligibility_evaluations_evaluated_at", "evaluated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    registry_source: Mapped[str] = mapped_column(String(50), nullable=False)
    registry_id: Mapped[str] = mapped_column(String(64), nullable=False)

    evaluation_version: Mapped[str] = mapped_column(String(20), nullable=False)
    patient_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    search_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieval_context: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), default=EvaluationStatus.COMPLETED.value, nullable=False
    )
    total_inclusion: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_exclusion: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    match_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    does_not_match_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unknown_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_message: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    profile: Mapped[PatientProfile] = relationship(back_populates="evaluations")
    criterion_results: Mapped[list[EligibilityCriterionResult]] = relationship(
        back_populates="evaluation",
        cascade="all, delete-orphan",
        order_by="EligibilityCriterionResult.criterion_id",
    )


class EligibilityCriterionResult(Base):
    """Per-criterion outcome with a self-contained snapshot and explanation."""

    __tablename__ = "eligibility_criterion_results"
    __table_args__ = (
        Index("ix_eligibility_criterion_results_evaluation_id", "evaluation_id"),
        Index("ix_eligibility_criterion_results_outcome", "outcome"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("eligibility_evaluations.id", ondelete="CASCADE"), nullable=False
    )
    # Reference to the extracted criterion, kept for provenance. SET NULL keeps the
    # result self-contained if the criterion is later re-extracted or deleted.
    trial_eligibility_criterion_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("trial_eligibility_criteria.id", ondelete="SET NULL"),
        nullable=True,
    )

    criterion_id: Mapped[str] = mapped_column(String(40), nullable=False)
    classification: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_description: Mapped[str | None] = mapped_column(Text, nullable=True)

    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    method: Mapped[str] = mapped_column(String(30), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    comparison: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    evaluation: Mapped[EligibilityEvaluation] = relationship(back_populates="criterion_results")
    evidence: Mapped[list[EligibilityEvidence]] = relationship(
        back_populates="criterion_result",
        cascade="all, delete-orphan",
        order_by="EligibilityEvidence.evidence_type",
    )


class EligibilityEvidence(Base):
    """Evidence supporting a criterion outcome.

    Evidence either points at a specific patient fact (with that fact's own
    source and recording time) or records that the required information is
    missing/unsupported. Evidence never fabricates a patient fact.
    """

    __tablename__ = "eligibility_evidence"
    __table_args__ = (
        Index("ix_eligibility_evidence_criterion_result_id", "criterion_result_id"),
        Index("ix_eligibility_evidence_fact_id", "patient_medical_fact_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    criterion_result_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("eligibility_criterion_results.id", ondelete="CASCADE"),
        nullable=False,
    )
    patient_medical_fact_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("patient_medical_facts.id", ondelete="SET NULL"), nullable=True
    )
    evidence_type: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    criterion_result: Mapped[EligibilityCriterionResult] = relationship(back_populates="evidence")


__all__ = [
    "EligibilityCriterionResult",
    "EligibilityEvaluation",
    "EligibilityEvidence",
    "PatientMedicalFact",
    "PatientProfile",
    "TrialEligibilityCriterion",
]
