"""Pydantic schemas for eligibility-criteria extraction and patient matching.

Safety framing (read carefully before changing any user-facing text here):

- Outcomes are three-state *information comparisons*: MATCH, DOES_NOT_MATCH,
  UNKNOWN. They are never a diagnosis, a treatment recommendation, or a
  declaration of clinical eligibility.
- No percentage is ever produced or presented as a probability of eligibility.
- A patient is never labelled "eligible" or "ineligible".
- UNKNOWN always means "additional information is required", never a match.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import RecruitmentStatus
from app.schemas.trial import TrialFreshnessResponse

MATCHING_NOTICE = (
    "These results compare the information you provided against published "
    "clinical trial eligibility criteria. They are informational only and are NOT "
    "a determination of clinical eligibility, a diagnosis, or a treatment "
    "recommendation. Final eligibility is always determined by authorised clinical "
    "investigators. TrialBridge does not claim that a registry 'recruiting' status "
    "confirms that any hospital site has an open slot."
)

CRITERIA_NOTICE = (
    "Criteria are extracted from public registry text. The original registry text "
    "is always preserved. Criteria that cannot be interpreted with confidence are "
    "kept for review and evaluate to UNKNOWN rather than being force-fit into an "
    "incorrect structure."
)

POTENTIAL_MATCH_MESSAGE = "Potential match based on the information provided."
ADDITIONAL_INFO_MESSAGE = "Additional information is required."
INCONSISTENT_MESSAGE = "One or more criteria appear inconsistent with the provided information."


# ----------------------------------------------------------------------
# Structured criteria
# ----------------------------------------------------------------------
class EligibilityCriterionResponse(BaseModel):
    """A structured representation of one registry eligibility criterion."""

    model_config = ConfigDict(from_attributes=True)

    criterion_id: str
    classification: str
    category: str
    original_text: str
    normalized_description: str | None = None
    operator: str
    value_min: float | None = None
    value_max: float | None = None
    value_text: str | None = None
    unit: str | None = None
    unit_normalized: str | None = None
    temporal_condition: str | None = None
    entities: dict[str, Any] = Field(default_factory=dict)
    confidence: float
    extraction_method: str
    requires_review: bool
    evidence_ref: dict[str, Any] = Field(default_factory=dict)
    extracted_at: datetime


class TrialEligibilityCriteriaResponse(BaseModel):
    """All structured criteria extracted for one trial."""

    trial_id: str
    registry_source: str
    registry_id: str
    total: int
    inclusion_count: int
    exclusion_count: int
    requires_review_count: int = 0
    extraction_version: str | None = None
    extracted_at: datetime | None = None
    criteria: list[EligibilityCriterionResponse] = Field(default_factory=list)
    notice: str = CRITERIA_NOTICE


class EligibilityExtractionRequest(BaseModel):
    """Request body for (re-)extracting a trial's eligibility criteria."""

    limit: int | None = Field(
        default=None,
        ge=1,
        le=1000,
        description="Optional cap on the number of criteria extracted.",
    )
    use_llm: bool = Field(
        default=False,
        description=(
            "Allow the optional LLM-assisted interpreter for complex criteria when "
            "configured. Disabled by default; deterministic extraction is used first."
        ),
    )


class PatientMatchRequest(BaseModel):
    """Optional controls for a patient-to-trial matching run.

    Every field is optional: when no ``query`` is supplied, a discovery query is
    derived from the patient's recorded conditions. Trial discovery uses the
    existing hybrid search engine, so only relevant trials are evaluated.
    """

    query: str | None = Field(
        default=None,
        max_length=500,
        description="Optional natural-language query used for trial discovery.",
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Maximum number of relevant trials to evaluate (clamped to the server limit).",
    )
    country: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    phase: str | None = Field(default=None, max_length=64, description="Study phase filter.")
    recruitment_status: RecruitmentStatus | None = Field(
        default=None,
        description="Filter by official overall recruitment status (registry record only).",
    )
    condition: str | None = Field(default=None, max_length=200)
    use_llm: bool = Field(
        default=False,
        description=(
            "Allow the optional LLM-assisted interpreter for complex criteria when "
            "configured. Disabled by default."
        ),
    )


# ----------------------------------------------------------------------
# Criterion-level evaluation
# ----------------------------------------------------------------------
class EligibilityEvidenceResponse(BaseModel):
    """Evidence behind a criterion outcome (a patient fact, or missing info)."""

    model_config = ConfigDict(from_attributes=True)

    evidence_type: str
    description: str
    patient_fact_id: str | None = None
    fact_display: str | None = None
    source: str | None = None
    recorded_at: datetime | None = None


class CriterionResultResponse(BaseModel):
    """The three-state outcome for a single criterion with its evidence."""

    criterion_id: str
    classification: str
    category: str
    original_text: str
    normalized_description: str | None = None
    outcome: str
    method: str
    explanation: str
    comparison: dict[str, Any] = Field(default_factory=dict)
    evidence: list[EligibilityEvidenceResponse] = Field(default_factory=list)


class MissingInformationItem(BaseModel):
    """A specific piece of information that would change an UNKNOWN outcome."""

    criterion_id: str | None = None
    category: str
    description: str


class TrialMatchResponse(BaseModel):
    """One explainable patient-to-trial potential match."""

    evaluation_id: str
    trial_id: str
    registry_source: str
    registry_id: str
    title: str
    conditions: list[str] = Field(default_factory=list)
    brief_summary: str | None = None
    recruitment_status: str
    study_phase: str | None = None
    locations: list[str] = Field(default_factory=list)
    countries: list[str] = Field(default_factory=list)
    source_url: str
    registry_last_updated_date: date | None = None
    registry_last_updated_raw: str | None = None

    total_inclusion: int
    total_exclusion: int
    match_count: int
    does_not_match_count: int
    unknown_count: int
    summary_message: str

    retrieval: dict[str, Any] = Field(
        default_factory=dict,
        description="How this trial was discovered (hybrid retrieval rank/score context).",
    )
    criteria: list[CriterionResultResponse] = Field(default_factory=list)
    missing_information: list[MissingInformationItem] = Field(default_factory=list)
    evaluated_at: datetime
    freshness: TrialFreshnessResponse | None = None


class PatientMatchResponse(BaseModel):
    """Envelope for a patient-to-trial matching run."""

    patient_profile_id: str
    patient_profile_version: int
    query: str
    limit: int
    applied_filters: dict[str, str] = Field(default_factory=dict)
    total_trials_evaluated: int
    results: list[TrialMatchResponse] = Field(default_factory=list)
    missing_information: list[MissingInformationItem] = Field(default_factory=list)
    retrieval_partial: bool = Field(
        default=False,
        description="True when one hybrid retrieval component failed or was unavailable.",
    )
    component_status: dict[str, str] = Field(default_factory=dict)
    generated_at: datetime
    notice: str = MATCHING_NOTICE


# ----------------------------------------------------------------------
# Evaluation history / detail
# ----------------------------------------------------------------------
class MatchSummaryResponse(BaseModel):
    """Compact summary of one stored evaluation."""

    model_config = ConfigDict(from_attributes=True)

    evaluation_id: str
    trial_id: str
    registry_source: str
    registry_id: str
    title: str | None = None
    recruitment_status: str | None = None
    status: str
    match_count: int
    does_not_match_count: int
    unknown_count: int
    summary_message: str
    evaluated_at: datetime


class PatientMatchHistoryResponse(BaseModel):
    """Evaluation history for a patient profile."""

    patient_profile_id: str
    total: int
    items: list[MatchSummaryResponse] = Field(default_factory=list)
    notice: str = MATCHING_NOTICE


class MatchEvaluationDetailResponse(BaseModel):
    """Full detail of a single stored evaluation."""

    evaluation_id: str
    patient_profile_id: str
    trial_id: str
    registry_source: str
    registry_id: str
    title: str
    status: str
    evaluation_version: str
    patient_profile_version: int
    search_query: str | None = None
    total_inclusion: int
    total_exclusion: int
    match_count: int
    does_not_match_count: int
    unknown_count: int
    summary_message: str
    retrieval: dict[str, Any] = Field(default_factory=dict)
    criteria: list[CriterionResultResponse] = Field(default_factory=list)
    missing_information: list[MissingInformationItem] = Field(default_factory=list)
    evaluated_at: datetime
    notice: str = MATCHING_NOTICE


__all__ = [
    "ADDITIONAL_INFO_MESSAGE",
    "CRITERIA_NOTICE",
    "INCONSISTENT_MESSAGE",
    "MATCHING_NOTICE",
    "POTENTIAL_MATCH_MESSAGE",
    "CriterionResultResponse",
    "EligibilityCriterionResponse",
    "EligibilityEvidenceResponse",
    "EligibilityExtractionRequest",
    "MatchEvaluationDetailResponse",
    "MatchSummaryResponse",
    "MissingInformationItem",
    "PatientMatchHistoryResponse",
    "PatientMatchRequest",
    "PatientMatchResponse",
    "TrialEligibilityCriteriaResponse",
    "TrialMatchResponse",
]
