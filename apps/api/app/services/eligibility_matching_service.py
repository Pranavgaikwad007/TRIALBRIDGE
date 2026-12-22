"""Explainable patient-to-trial matching workflow.

Pipeline:

1. Load the (synthetic/authorised) patient profile and its sourced facts.
2. Discover relevant trials through the **existing hybrid search engine** — never
   by evaluating every trial in the registry.
3. Extract (or reuse) each trial's structured eligibility criteria.
4. Evaluate each criterion deterministically against the patient information and
   record the three-state outcome, its evidence and its explanation.
5. Return potential matches, explicitly listing the information that is missing.

Safety framing is enforced throughout: outcomes are never a diagnosis, a
treatment recommendation, or a declaration of clinical eligibility; no
percentage is computed; and UNKNOWN is never surfaced as a match.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.base import utc_now
from app.models.eligibility import (
    EligibilityCriterionResult,
    EligibilityEvaluation,
    PatientMedicalFact,
    PatientProfile,
)
from app.models.enums import (
    EvaluationStatus,
    EvidenceType,
    PatientFactType,
)
from app.models.trial import Trial
from app.repositories.eligibility_repository import (
    CriterionResultEntry,
    EligibilityRepository,
)
from app.repositories.patient_repository import PatientRepository
from app.schemas.eligibility import (
    ADDITIONAL_INFO_MESSAGE,
    INCONSISTENT_MESSAGE,
    POTENTIAL_MATCH_MESSAGE,
    CriterionResultResponse,
    EligibilityEvidenceResponse,
    MatchEvaluationDetailResponse,
    MatchSummaryResponse,
    MissingInformationItem,
    PatientMatchHistoryResponse,
    PatientMatchResponse,
    TrialMatchResponse,
)
from app.services.eligibility_criteria_service import EligibilityCriteriaService
from app.services.eligibility_evaluator import (
    CriterionEvaluation,
    PatientContext,
    build_patient_context,
    evaluate_criterion,
)
from app.services.hybrid_search_service import (
    HybridSearchFilters,
    HybridSearchService,
)
from app.services.trial_service import TrialService

logger = logging.getLogger(__name__)

EVALUATION_VERSION = "1.0.0"


class EligibilityMatchingError(RuntimeError):
    """Raised when a matching run cannot proceed (e.g. profile missing)."""


class EligibilityMatchingService:
    """Orchestrates explainable patient-to-trial matching and evaluation history."""

    def __init__(
        self,
        session: Session,
        settings: Settings | None = None,
        *,
        hybrid: HybridSearchService | None = None,
        criteria_service: EligibilityCriteriaService | None = None,
    ) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.hybrid = hybrid or HybridSearchService.from_settings(session, self.settings)
        self.criteria_service = criteria_service or EligibilityCriteriaService(
            session, self.settings
        )
        self.patient_repo = PatientRepository(session)
        self.repo = EligibilityRepository(session)
        self.trial_service = TrialService(session, self.settings)

    # ------------------------------------------------------------------
    # Public entry points
    # ------------------------------------------------------------------
    def match(
        self,
        profile_id: str,
        *,
        query: str | None = None,
        limit: int | None = None,
        filters: HybridSearchFilters | None = None,
        use_llm: bool = False,
    ) -> PatientMatchResponse:
        """Run a matching pass for a patient profile and store the evaluations."""
        profile = self.patient_repo.get_profile(profile_id, include_facts=True)
        if profile is None:
            raise EligibilityMatchingError(f"Patient profile '{profile_id}' not found.")
        facts = list(profile.facts)
        patient = build_patient_context(profile, facts)

        effective_query = (query or "").strip() or self._derive_query(profile, facts)
        resolved_filters = filters or HybridSearchFilters()
        trial_limit = limit or self.settings.matching_trial_limit
        trial_limit = max(1, min(trial_limit, self.settings.matching_max_trial_limit))

        outcome = self.hybrid.search(effective_query, limit=trial_limit, filters=resolved_filters)
        now = utc_now()

        results: list[TrialMatchResponse] = []
        aggregate_missing: dict[tuple[str, str], MissingInformationItem] = {}
        for candidate in outcome.candidates:
            trial = candidate.trial
            try:
                result = self._evaluate_trial(
                    profile=profile,
                    trial=trial,
                    patient=patient,
                    query=effective_query,
                    retrieval=self._retrieval_context(candidate),
                    use_llm=use_llm,
                    now=now,
                )
            except Exception:  # one trial's failure must not fail the whole run
                logger.exception("Failed to evaluate trial %s for patient matching.", trial.id)
                continue
            results.append(result)
            for item in result.missing_information:
                aggregate_missing.setdefault((item.category, item.description), item)

        self.session.commit()
        return PatientMatchResponse(
            patient_profile_id=profile.id,
            patient_profile_version=profile.profile_version,
            query=effective_query,
            limit=trial_limit,
            applied_filters=self._applied_filters(resolved_filters),
            total_trials_evaluated=len(results),
            results=results,
            missing_information=list(aggregate_missing.values()),
            retrieval_partial=outcome.diagnostics.partial,
            component_status=dict(outcome.diagnostics.component_status),
            generated_at=now,
        )

    def history(
        self, profile_id: str, *, limit: int = 50, offset: int = 0
    ) -> PatientMatchHistoryResponse:
        evaluations, total = self.repo.list_evaluations(profile_id, limit=limit, offset=offset)
        titles = self._trial_titles([item.trial_id for item in evaluations])
        return PatientMatchHistoryResponse(
            patient_profile_id=profile_id,
            total=total,
            items=[
                MatchSummaryResponse(
                    evaluation_id=item.id,
                    trial_id=item.trial_id,
                    registry_source=item.registry_source,
                    registry_id=item.registry_id,
                    title=titles.get(item.trial_id),
                    recruitment_status=None,
                    status=item.status,
                    match_count=item.match_count,
                    does_not_match_count=item.does_not_match_count,
                    unknown_count=item.unknown_count,
                    summary_message=item.summary_message,
                    evaluated_at=item.evaluated_at,
                )
                for item in evaluations
            ],
        )

    def evaluation_detail(self, evaluation_id: str) -> MatchEvaluationDetailResponse | None:
        evaluation = self.repo.get_evaluation(evaluation_id)
        if evaluation is None:
            return None
        trials = self.repo.get_trials_by_ids([evaluation.trial_id])
        trial = trials.get(evaluation.trial_id)
        fact_display = self._fact_display_map_for_evaluation(evaluation)
        criteria = [
            self._result_response(result, fact_display) for result in evaluation.criterion_results
        ]
        return MatchEvaluationDetailResponse(
            evaluation_id=evaluation.id,
            patient_profile_id=evaluation.patient_profile_id,
            trial_id=evaluation.trial_id,
            registry_source=evaluation.registry_source,
            registry_id=evaluation.registry_id,
            title=trial.official_title if trial else evaluation.registry_id,
            status=evaluation.status,
            evaluation_version=evaluation.evaluation_version,
            patient_profile_version=evaluation.patient_profile_version,
            search_query=evaluation.search_query,
            total_inclusion=evaluation.total_inclusion,
            total_exclusion=evaluation.total_exclusion,
            match_count=evaluation.match_count,
            does_not_match_count=evaluation.does_not_match_count,
            unknown_count=evaluation.unknown_count,
            summary_message=evaluation.summary_message,
            retrieval=dict(evaluation.retrieval_context or {}),
            criteria=criteria,
            missing_information=self._missing_from_results(evaluation.criterion_results),
            evaluated_at=evaluation.evaluated_at,
        )

    # ------------------------------------------------------------------
    # Per-trial evaluation
    # ------------------------------------------------------------------
    def _evaluate_trial(
        self,
        *,
        profile: PatientProfile,
        trial: Trial,
        patient: PatientContext,
        query: str,
        retrieval: dict[str, Any],
        use_llm: bool,
        now: datetime,
    ) -> TrialMatchResponse:
        criteria_rows = self.criteria_service.ensure_criteria(
            trial, use_llm=use_llm, commit=False
        )
        evaluation_header = self.repo.create_evaluation(
            profile=profile,
            trial=trial,
            evaluation_version=EVALUATION_VERSION,
            patient_profile_version=profile.profile_version,
            search_query=query,
            retrieval_context=retrieval,
        )

        entries: list[CriterionResultEntry] = []
        for criterion in criteria_rows:
            outcome: CriterionEvaluation = evaluate_criterion(criterion, patient, now=now)
            entries.append(
                CriterionResultEntry(
                    criterion_id=criterion.criterion_id,
                    classification=criterion.classification,
                    category=criterion.category,
                    original_text=criterion.original_text,
                    normalized_description=criterion.normalized_description,
                    criterion_db_id=criterion.id,
                    evaluation=outcome,
                    evidence=outcome.evidence,
                )
            )
        self.repo.add_results(evaluation_header, entries)
        self.repo.recompute_counts(evaluation_header)

        inclusive_total = evaluation_header.total_inclusion + evaluation_header.total_exclusion
        summary = self._summary_message(
            does_not_match=evaluation_header.does_not_match_count,
            unknown=evaluation_header.unknown_count,
            total=inclusive_total,
        )
        self.repo.finalize_evaluation(
            evaluation_header, status=EvaluationStatus.COMPLETED.value, summary_message=summary
        )

        fact_display = {fact.id: (fact.display or fact.code) for fact in patient.facts if fact.id}
        criteria_responses = [
            self._result_response(result, fact_display)
            for result in evaluation_header.criterion_results
        ]
        missing = self._missing_from_results(evaluation_header.criterion_results)
        return self._trial_response(
            trial, evaluation_header, criteria_responses, missing, retrieval
        )

    def _trial_response(
        self,
        trial: Trial,
        evaluation: EligibilityEvaluation,
        criteria: list[CriterionResultResponse],
        missing: list[MissingInformationItem],
        retrieval: dict[str, Any],
    ) -> TrialMatchResponse:
        return TrialMatchResponse(
            evaluation_id=evaluation.id,
            trial_id=trial.id,
            registry_source=trial.registry_source,
            registry_id=trial.registry_id,
            title=trial.official_title,
            conditions=list(trial.conditions or []),
            brief_summary=trial.brief_summary,
            recruitment_status=trial.recruitment_status,
            study_phase=trial.study_phase,
            locations=_locations_for(trial),
            countries=_countries_for(trial),
            source_url=trial.registry_url,
            registry_last_updated_date=trial.registry_last_updated_date,
            registry_last_updated_raw=trial.registry_last_updated_raw,
            total_inclusion=evaluation.total_inclusion,
            total_exclusion=evaluation.total_exclusion,
            match_count=evaluation.match_count,
            does_not_match_count=evaluation.does_not_match_count,
            unknown_count=evaluation.unknown_count,
            summary_message=evaluation.summary_message,
            retrieval=retrieval,
            criteria=criteria,
            missing_information=missing,
            evaluated_at=evaluation.evaluated_at,
            freshness=self.trial_service.freshness_for(trial),
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _summary_message(*, does_not_match: int, unknown: int, total: int) -> str:
        if does_not_match > 0:
            return INCONSISTENT_MESSAGE
        if unknown > 0 or total == 0:
            return ADDITIONAL_INFO_MESSAGE
        return POTENTIAL_MATCH_MESSAGE

    @staticmethod
    def _retrieval_context(candidate: Any) -> dict[str, Any]:
        return {
            "final_score": round(candidate.final_score, 6),
            "rrf_score": round(candidate.rrf_score, 6),
            "bm25_rank": candidate.bm25_rank,
            "semantic_rank": candidate.semantic_rank,
            "note": (
                "Retrieval rank/score reflects textual relevance only; it is never a clinical "
                "eligibility judgement."
            ),
        }

    @staticmethod
    def _applied_filters(filters: HybridSearchFilters) -> dict[str, str]:
        applied: dict[str, str] = {}
        if filters.recruitment_status:
            applied["recruitment_status"] = filters.recruitment_status
        if filters.country:
            applied["country"] = filters.country
        if filters.city:
            applied["city"] = filters.city
        if filters.study_phase:
            applied["phase"] = filters.study_phase
        if filters.condition:
            applied["condition"] = filters.condition
        return applied

    @staticmethod
    def _derive_query(profile: PatientProfile, facts: list[PatientMedicalFact]) -> str:
        """Build a discovery query from the profile when the caller provides none."""
        parts: list[str] = []
        for fact in facts:
            if fact.fact_type in {
                PatientFactType.CONDITION.value,
                PatientFactType.MEDICAL_HISTORY.value,
            }:
                label = (fact.display or fact.code or "").strip()
                if label:
                    parts.append(label)
        if not parts:
            label = (profile.display_label or "").strip()
            parts.append(label or "clinical trial")
        # De-duplicate while preserving order.
        seen: set[str] = set()
        unique: list[str] = []
        for part in parts:
            key = part.lower()
            if key not in seen:
                seen.add(key)
                unique.append(part)
        return " ".join(unique)

    def _result_response(
        self,
        result: EligibilityCriterionResult,
        fact_display: dict[str, str],
    ) -> CriterionResultResponse:
        return CriterionResultResponse(
            criterion_id=result.criterion_id,
            classification=result.classification,
            category=result.category,
            original_text=result.original_text,
            normalized_description=result.normalized_description,
            outcome=result.outcome,
            method=result.method,
            explanation=result.explanation,
            comparison=dict(result.comparison or {}),
            evidence=[
                EligibilityEvidenceResponse(
                    evidence_type=evidence.evidence_type,
                    description=evidence.description,
                    patient_fact_id=evidence.patient_medical_fact_id,
                    fact_display=(
                        fact_display.get(evidence.patient_medical_fact_id or "")
                        if evidence.patient_medical_fact_id
                        else None
                    ),
                    source=evidence.source,
                    recorded_at=evidence.recorded_at,
                )
                for evidence in result.evidence
            ],
        )

    @staticmethod
    def _missing_from_results(
        results: list[EligibilityCriterionResult],
    ) -> list[MissingInformationItem]:
        items: list[MissingInformationItem] = []
        seen: set[tuple[str, str]] = set()
        for result in results:
            for evidence in result.evidence:
                if evidence.evidence_type != EvidenceType.MISSING_INFORMATION.value:
                    continue
                key = (result.criterion_id, evidence.description)
                if key in seen:
                    continue
                seen.add(key)
                items.append(
                    MissingInformationItem(
                        criterion_id=result.criterion_id,
                        category=result.category,
                        description=evidence.description,
                    )
                )
        return items

    def _trial_titles(self, trial_ids: list[str]) -> dict[str, str]:
        return {
            trial_id: trial.official_title
            for trial_id, trial in self.repo.get_trials_by_ids(trial_ids).items()
        }

    def _fact_display_map_for_evaluation(
        self, evaluation: EligibilityEvaluation
    ) -> dict[str, str]:
        fact_ids = {
            evidence.patient_medical_fact_id
            for result in evaluation.criterion_results
            for evidence in result.evidence
            if evidence.patient_medical_fact_id
        }
        if not fact_ids:
            return {}
        facts = [
            self.patient_repo.get_fact(fact_id) for fact_id in fact_ids
        ]
        return {
            fact.id: (fact.display or fact.code or "")
            for fact in facts
            if fact is not None
        }


def _locations_for(trial: Trial, *, limit: int = 10) -> list[str]:
    labels: list[str] = []
    seen: set[str] = set()
    for location in trial.locations:
        city = (location.city or "").strip()
        country = (location.country or "").strip()
        label = ", ".join(part for part in (city, country) if part)
        if not label or label in seen:
            continue
        seen.add(label)
        labels.append(label)
        if len(labels) >= limit:
            break
    return labels


def _countries_for(trial: Trial) -> list[str]:
    return sorted(
        {(location.country or "").strip() for location in trial.locations if location.country}
    )


__all__ = [
    "EVALUATION_VERSION",
    "EligibilityMatchingError",
    "EligibilityMatchingService",
]
