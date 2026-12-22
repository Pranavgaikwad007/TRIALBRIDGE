"""Service for extracting and reading a trial's structured eligibility criteria."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.models.eligibility import TrialEligibilityCriterion
from app.models.enums import CriterionClassification
from app.models.trial import Trial
from app.repositories.eligibility_repository import EligibilityRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.eligibility import (
    EligibilityCriterionResponse,
    TrialEligibilityCriteriaResponse,
)
from app.services.criteria_extraction import (
    EXTRACTION_VERSION,
    EligibilityCriteriaExtractor,
)
from app.services.eligibility_llm import EligibilityLLMClient


class EligibilityCriteriaService:
    """Extract, persist and read structured criteria for a trial.

    Extraction is deterministic by default; the optional LLM interpreter is only
    consulted when explicitly requested *and* enabled in configuration.
    """

    def __init__(
        self,
        session,
        settings: Settings | None = None,
        *,
        extractor: EligibilityCriteriaExtractor | None = None,
        llm: EligibilityLLMClient | None = None,
    ) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.repo = EligibilityRepository(session)
        self.trial_repo = TrialRepository(session)
        self.extractor = extractor or EligibilityCriteriaExtractor(self.settings)
        self.llm = llm or EligibilityLLMClient(self.settings)

    # ------------------------------------------------------------------
    def extract_and_store(
        self,
        trial: Trial,
        *,
        use_llm: bool = False,
        limit: int | None = None,
        commit: bool = True,
    ) -> list[TrialEligibilityCriterion]:
        """(Re-)extract a trial's criteria and persist them.

        Re-extraction replaces the stored criteria for the trial; the original
        registry text is preserved on every row.
        """
        llm = self.llm if (use_llm and self.llm.is_configured()) else None
        extracted = self.extractor.extract(
            trial, use_llm=use_llm, limit=limit, llm=llm
        )
        rows = self.repo.replace_criteria(
            trial, extracted, extraction_version=EXTRACTION_VERSION
        )
        if commit:
            self.session.commit()
        return rows

    def ensure_criteria(
        self,
        trial: Trial,
        *,
        use_llm: bool = False,
        commit: bool = True,
    ) -> list[TrialEligibilityCriterion]:
        """Return stored criteria, extracting them on demand when none exist."""
        if not self.settings.eligibility_extraction_enabled:
            return self.repo.get_criteria(trial.id)
        existing = self.repo.get_criteria(trial.id)
        if existing:
            return existing
        return self.extract_and_store(trial, use_llm=use_llm, commit=commit)

    # ------------------------------------------------------------------
    def criteria_for_registry_id(
        self,
        registry_id: str,
        *,
        registry_source: str | None = None,
        use_llm: bool = False,
    ) -> TrialEligibilityCriteriaResponse | None:
        trial = self.trial_repo.get_by_registry_id(
            registry_id, registry_source=registry_source, include_relations=False
        )
        if trial is None:
            return None
        rows = self.ensure_criteria(trial, use_llm=use_llm, commit=True)
        return self.build_response(trial, rows)

    def extract_for_registry_id(
        self,
        registry_id: str,
        *,
        registry_source: str | None = None,
        use_llm: bool = False,
        limit: int | None = None,
    ) -> TrialEligibilityCriteriaResponse | None:
        """(Re-)extract and persist a trial's criteria, looking it up by registry id."""
        trial = self.trial_repo.get_by_registry_id(
            registry_id, registry_source=registry_source, include_relations=False
        )
        if trial is None:
            return None
        rows = self.extract_and_store(trial, use_llm=use_llm, limit=limit, commit=True)
        return self.build_response(trial, rows)

    @staticmethod
    def build_response(
        trial: Trial, rows: list[TrialEligibilityCriterion]
    ) -> TrialEligibilityCriteriaResponse:
        inclusion = sum(
            1 for row in rows if row.classification == CriterionClassification.INCLUSION.value
        )
        exclusion = sum(
            1 for row in rows if row.classification == CriterionClassification.EXCLUSION.value
        )
        requires_review = sum(1 for row in rows if row.requires_review)
        extraction_version = rows[0].extraction_version if rows else None
        extracted_at = max((row.extracted_at for row in rows), default=None)
        return TrialEligibilityCriteriaResponse(
            trial_id=trial.id,
            registry_source=trial.registry_source,
            registry_id=trial.registry_id,
            total=len(rows),
            inclusion_count=inclusion,
            exclusion_count=exclusion,
            requires_review_count=requires_review,
            extraction_version=extraction_version,
            extracted_at=extracted_at,
            criteria=[EligibilityCriterionResponse.model_validate(row) for row in rows],
        )


__all__ = ["EligibilityCriteriaService"]
