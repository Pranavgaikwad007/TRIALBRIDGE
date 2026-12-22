"""Repository for extracted criteria, evaluation headers, results, and evidence.

Every evaluation is stored as an immutable header plus per-criterion results and
the evidence behind each outcome, so evaluation history is preserved when the
patient profile changes. Criterion provenance (the original registry text) is
kept on both the criterion and the result row.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import utc_now
from app.models.eligibility import (
    EligibilityCriterionResult,
    EligibilityEvaluation,
    EligibilityEvidence,
    PatientProfile,
    TrialEligibilityCriterion,
)
from app.models.enums import EvaluationStatus
from app.models.trial import Trial
from app.services.criteria_extraction import ExtractedCriterion
from app.services.eligibility_evaluator import CriterionEvaluation, EvidenceItem


@dataclass
class CriterionResultEntry:
    """A criterion's deterministic evaluation ready to be persisted."""

    criterion_id: str
    classification: str
    category: str
    original_text: str
    normalized_description: str | None
    criterion_db_id: str | None
    evaluation: CriterionEvaluation
    evidence: list[EvidenceItem] = field(default_factory=list)


class EligibilityRepository:
    """Persistence for structured criteria and explainable evaluations."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Structured criteria
    # ------------------------------------------------------------------
    def replace_criteria(
        self,
        trial: Trial,
        criteria: list[ExtractedCriterion],
        *,
        extraction_version: str,
    ) -> list[TrialEligibilityCriterion]:
        """Replace a trial's stored criteria with a fresh extraction, preserving provenance.

        Criteria are derived, rebuildable data, so a re-extraction replaces the
        previous rows. Criterion results reference the criterion only for
        provenance (``ON DELETE SET NULL``), so history is unaffected.
        """
        self.session.execute(
            delete(TrialEligibilityCriterion).where(TrialEligibilityCriterion.trial_id == trial.id)
        )
        self.session.flush()
        created: list[TrialEligibilityCriterion] = []
        for item in criteria:
            row = TrialEligibilityCriterion(
                trial_id=trial.id,
                registry_source=trial.registry_source,
                registry_id=trial.registry_id,
                criterion_id=item.criterion_id,
                classification=item.classification,
                category=item.category,
                original_text=item.original_text,
                normalized_description=item.normalized_description,
                operator=item.operator,
                value_min=item.value_min,
                value_max=item.value_max,
                value_text=item.value_text,
                unit=item.unit,
                unit_normalized=item.unit_normalized,
                temporal_condition=item.temporal_condition,
                entities=dict(item.entities or {}),
                confidence=item.confidence,
                extraction_method=item.extraction_method,
                requires_review=item.requires_review,
                evidence_ref=dict(item.evidence_ref or {}),
                source_hash=item.source_hash,
                extraction_version=extraction_version,
                extracted_at=utc_now(),
            )
            self.session.add(row)
            created.append(row)
        self.session.flush()
        return created

    def get_criteria(self, trial_id: str) -> list[TrialEligibilityCriterion]:
        return list(
            self.session.execute(
                select(TrialEligibilityCriterion)
                .where(TrialEligibilityCriterion.trial_id == trial_id)
                .order_by(
                    TrialEligibilityCriterion.classification.asc(),
                    TrialEligibilityCriterion.criterion_id.asc(),
                )
            )
            .scalars()
            .all()
        )

    def criteria_meta(self, trial_id: str) -> tuple[str | None, Any] | None:
        row = self.session.execute(
            select(
                TrialEligibilityCriterion.extraction_version,
                TrialEligibilityCriterion.extracted_at,
            )
            .where(TrialEligibilityCriterion.trial_id == trial_id)
            .order_by(TrialEligibilityCriterion.extracted_at.desc())
            .limit(1)
        ).first()
        return (row[0], row[1]) if row else None

    # ------------------------------------------------------------------
    # Evaluations
    # ------------------------------------------------------------------
    def create_evaluation(
        self,
        *,
        profile: PatientProfile,
        trial: Trial,
        evaluation_version: str,
        patient_profile_version: int,
        search_query: str | None,
        retrieval_context: dict[str, Any] | None = None,
    ) -> EligibilityEvaluation:
        evaluation = EligibilityEvaluation(
            patient_profile_id=profile.id,
            trial_id=trial.id,
            registry_source=trial.registry_source,
            registry_id=trial.registry_id,
            evaluation_version=evaluation_version,
            patient_profile_version=patient_profile_version,
            search_query=search_query,
            retrieval_context=dict(retrieval_context or {}),
            status=EvaluationStatus.COMPLETED.value,
            summary_message="",
        )
        self.session.add(evaluation)
        self.session.flush()
        return evaluation

    def add_results(
        self, evaluation: EligibilityEvaluation, entries: list[CriterionResultEntry]
    ) -> list[EligibilityCriterionResult]:
        results: list[EligibilityCriterionResult] = []
        for entry in entries:
            result = EligibilityCriterionResult(
                evaluation_id=evaluation.id,
                trial_eligibility_criterion_id=entry.criterion_db_id,
                criterion_id=entry.criterion_id,
                classification=entry.classification,
                category=entry.category,
                original_text=entry.original_text,
                normalized_description=entry.normalized_description,
                outcome=entry.evaluation.outcome,
                method=entry.evaluation.method,
                explanation=entry.evaluation.explanation,
                comparison=dict(entry.evaluation.comparison or {}),
                evaluated_at=utc_now(),
            )
            for evidence in entry.evidence:
                result.evidence.append(
                    EligibilityEvidence(
                        patient_medical_fact_id=evidence.patient_fact_id,
                        evidence_type=evidence.evidence_type,
                        description=evidence.description,
                        source=evidence.source,
                        recorded_at=evidence.recorded_at,
                    )
                )
            self.session.add(result)
            results.append(result)
        self.session.flush()
        return results

    def recompute_counts(self, evaluation: EligibilityEvaluation) -> None:
        rows = self.session.execute(
            select(
                EligibilityCriterionResult.classification,
                EligibilityCriterionResult.outcome,
                func.count(EligibilityCriterionResult.id),
            )
            .where(EligibilityCriterionResult.evaluation_id == evaluation.id)
            .group_by(EligibilityCriterionResult.classification, EligibilityCriterionResult.outcome)
        ).all()

        totals = {"INCLUSION": 0, "EXCLUSION": 0}
        counts = {"MATCH": 0, "DOES_NOT_MATCH": 0, "UNKNOWN": 0}
        for classification, outcome, count in rows:
            if classification in totals:
                totals[classification] += int(count)
            if outcome in counts:
                counts[outcome] += int(count)
        evaluation.total_inclusion = totals["INCLUSION"]
        evaluation.total_exclusion = totals["EXCLUSION"]
        evaluation.match_count = counts["MATCH"]
        evaluation.does_not_match_count = counts["DOES_NOT_MATCH"]
        evaluation.unknown_count = counts["UNKNOWN"]
        self.session.flush()

    def finalize_evaluation(
        self,
        evaluation: EligibilityEvaluation,
        *,
        status: str,
        summary_message: str,
    ) -> None:
        evaluation.status = status
        evaluation.summary_message = summary_message
        self.session.flush()

    # ------------------------------------------------------------------
    def get_evaluation(self, evaluation_id: str) -> EligibilityEvaluation | None:
        stmt = (
            select(EligibilityEvaluation)
            .where(EligibilityEvaluation.id == evaluation_id)
            .options(
                selectinload(EligibilityEvaluation.criterion_results).selectinload(
                    EligibilityCriterionResult.evidence
                )
            )
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_evaluations(
        self, profile_id: str, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[EligibilityEvaluation], int]:
        count = int(
            self.session.execute(
                select(func.count(EligibilityEvaluation.id)).where(
                    EligibilityEvaluation.patient_profile_id == profile_id
                )
            ).scalar_one()
        )
        stmt = (
            select(EligibilityEvaluation)
            .where(EligibilityEvaluation.patient_profile_id == profile_id)
            .order_by(EligibilityEvaluation.evaluated_at.desc(), EligibilityEvaluation.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all()), count

    def get_trials_by_ids(self, ids: list[str]) -> dict[str, Trial]:
        if not ids:
            return {}
        rows = self.session.execute(
            select(Trial).where(Trial.id.in_(ids)).options(selectinload(Trial.locations))
        ).scalars()
        return {trial.id: trial for trial in rows}


__all__ = ["CriterionResultEntry", "EligibilityRepository"]
