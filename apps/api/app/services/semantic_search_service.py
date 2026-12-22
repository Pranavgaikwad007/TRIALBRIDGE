"""Semantic retrieval over the vector index, resolved against PostgreSQL.

The service never returns vector-store data directly: hits are always resolved
back to the authoritative PostgreSQL trial records, and any hit whose trial can no
longer be found (deleted, or never committed) is skipped. Similarity scores are a
**discovery signal only** and are never a clinical eligibility decision or a
probability of enrolment success.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.vector_store import VectorQueryHit, VectorStore, get_vector_store
from app.models.trial import Trial
from app.repositories.trial_repository import TrialRepository
from app.schemas.semantic import (
    SIMILARITY_NOTICE,
    SemanticSearchResponse,
    SemanticSearchResult,
)
from app.services.embedding_service import EmbeddingModel, get_embedding_model
from app.services.trial_service import TrialService

logger = logging.getLogger(__name__)

# A single constant re-exported for callers that need the disclaimer text.
DISCOVERY_SIGNAL_NOTICE = SIMILARITY_NOTICE


@dataclass(frozen=True)
class SemanticSearchFilters:
    """Optional metadata filters narrowing semantic retrieval."""

    recruitment_status: str | None = None
    country: str | None = None
    study_phase: str | None = None
    condition: str | None = None


@dataclass(frozen=True)
class SemanticSearchHit:
    """A resolved retrieval hit: an authoritative trial plus its similarity score."""

    trial: Trial
    score: float


class SemanticSearchConfigError(RuntimeError):
    """Raised when semantic search cannot run under the current configuration."""


class SemanticSearchService:
    """Embeds a natural-language query and resolves relevant trials from PostgreSQL."""

    def __init__(
        self,
        session: Session,
        model: EmbeddingModel,
        store: VectorStore,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.model = model
        self.store = store
        self.settings = settings or get_settings()
        self.trial_repo = TrialRepository(session)

    @classmethod
    def from_settings(
        cls,
        session: Session,
        settings: Settings | None = None,
        *,
        model: EmbeddingModel | None = None,
        store: VectorStore | None = None,
    ) -> SemanticSearchService:
        resolved = settings or get_settings()
        return cls(
            session,
            model or get_embedding_model(resolved),
            store or get_vector_store(resolved),
            resolved,
        )

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------
    def _store_where(self, filters: SemanticSearchFilters) -> dict[str, object] | None:
        """Exact-match filters pushed down to the vector store (where supported)."""
        where: dict[str, object] = {}
        if filters.recruitment_status:
            where["recruitment_status"] = filters.recruitment_status
        return where or None

    @staticmethod
    def _passes_post_filters(metadata: dict[str, object], filters: SemanticSearchFilters) -> bool:
        """Multi-valued filters applied after retrieval (country/condition/phase)."""
        if filters.country:
            countries = _split_csv(metadata.get("countries_csv"))
            needle = filters.country.lower()
            if not any(needle in value.lower() for value in countries):
                return False
        if filters.condition:
            conditions = _split_csv(metadata.get("conditions_csv"))
            needle = filters.condition.lower()
            if not any(needle in value.lower() for value in conditions):
                return False
        if filters.study_phase:
            phase = str(metadata.get("study_phase") or "").lower()
            if filters.study_phase.lower() not in phase:
                return False
        return True

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------
    def search(
        self,
        query: str,
        *,
        limit: int | None = None,
        filters: SemanticSearchFilters | None = None,
    ) -> list[SemanticSearchHit]:
        """Return the most semantically relevant trials for ``query``."""
        if not self.settings.semantic_search_enabled:
            raise SemanticSearchConfigError(
                "Semantic search is disabled (SEMANTIC_SEARCH_ENABLED=false)."
            )
        text = (query or "").strip()
        if not text:
            return []

        resolved_limit = limit or self.settings.semantic_search_default_limit
        resolved_limit = max(1, min(resolved_limit, self.settings.semantic_search_max_limit))
        resolved_filters = filters or SemanticSearchFilters()

        embedding = self.model.encode([text])[0]
        candidate_limit = resolved_limit * self.settings.semantic_search_candidate_multiplier
        hits = self.store.query(
            embedding,
            limit=candidate_limit,
            where=self._store_where(resolved_filters),
        )
        return self._resolve(hits, resolved_filters, resolved_limit)

    def _resolve(
        self,
        hits: list[VectorQueryHit],
        filters: SemanticSearchFilters,
        limit: int,
    ) -> list[SemanticSearchHit]:
        """Collapse hits per trial, keep the best score, and resolve to the database."""
        best_scores: dict[str, float] = {}
        order: list[str] = []
        for hit in hits:
            if not self._passes_post_filters(hit.metadata, filters):
                continue
            trial_id = _trial_id_for_hit(hit)
            if not trial_id:
                continue
            if trial_id not in best_scores:
                best_scores[trial_id] = hit.score
                order.append(trial_id)
            elif hit.score > best_scores[trial_id]:
                best_scores[trial_id] = hit.score

        if not order:
            return []

        trials = {trial.id: trial for trial in self.trial_repo.get_many_by_ids(order)}
        results: list[SemanticSearchHit] = []
        for trial_id in order:
            trial = trials.get(trial_id)
            if trial is None:
                # The vector index is derived; a stale hit for a removed trial is
                # skipped rather than surfaced (PostgreSQL is the source of truth).
                logger.info("Skipping semantic hit for missing trial %s.", trial_id)
                continue
            results.append(SemanticSearchHit(trial=trial, score=best_scores[trial_id]))

        results.sort(key=lambda item: item.score, reverse=True)
        return results[:limit]


def _locations_for(trial: Trial, *, limit: int = 10) -> list[str]:
    """Human-readable ``City, Country`` site labels (deduplicated, capped)."""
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
    countries = {
        (location.country or "").strip() for location in trial.locations if location.country
    }
    return sorted(countries)


def _applied_filters(filters: SemanticSearchFilters) -> dict[str, str]:
    applied: dict[str, str] = {}
    if filters.recruitment_status:
        applied["recruitment_status"] = filters.recruitment_status
    if filters.country:
        applied["country"] = filters.country
    if filters.study_phase:
        applied["study_phase"] = filters.study_phase
    if filters.condition:
        applied["condition"] = filters.condition
    return applied


def build_semantic_search_response(
    hits: list[SemanticSearchHit],
    *,
    query: str,
    limit: int,
    filters: SemanticSearchFilters,
    trial_service: TrialService,
) -> SemanticSearchResponse:
    """Map resolved hits to the public response schema (no internal embedding data)."""
    results = [
        SemanticSearchResult(
            trial_id=hit.trial.id,
            registry_source=hit.trial.registry_source,
            registry_id=hit.trial.registry_id,
            title=hit.trial.official_title,
            brief_summary=hit.trial.brief_summary,
            conditions=list(hit.trial.conditions or []),
            recruitment_status=hit.trial.recruitment_status,
            study_phase=hit.trial.study_phase,
            locations=_locations_for(hit.trial),
            countries=_countries_for(hit.trial),
            similarity_score=round(hit.score, 6),
            source_url=hit.trial.registry_url,
            registry_last_updated_date=hit.trial.registry_last_updated_date,
            registry_last_updated_raw=hit.trial.registry_last_updated_raw,
            freshness=trial_service.freshness_for(hit.trial),
        )
        for hit in hits
    ]
    return SemanticSearchResponse(
        query=query,
        limit=limit,
        total=len(results),
        results=results,
        applied_filters=_applied_filters(filters),
    )


def semantic_search(
    session: Session,
    *,
    query: str,
    limit: int | None = None,
    filters: SemanticSearchFilters | None = None,
    settings: Settings | None = None,
    model: EmbeddingModel | None = None,
    store: VectorStore | None = None,
) -> SemanticSearchResponse:
    """Convenience entry point: run semantic retrieval and build the response."""
    resolved = settings or get_settings()
    service = SemanticSearchService(
        session,
        model or get_embedding_model(resolved),
        store or get_vector_store(resolved),
        resolved,
    )
    resolved_filters = filters or SemanticSearchFilters()
    effective_limit = limit or resolved.semantic_search_default_limit
    effective_limit = max(1, min(effective_limit, resolved.semantic_search_max_limit))
    hits = service.search(query, limit=effective_limit, filters=resolved_filters)
    return build_semantic_search_response(
        hits,
        query=query,
        limit=effective_limit,
        filters=resolved_filters,
        trial_service=TrialService(session, resolved),
    )


def _split_csv(value: object) -> list[str]:
    return [part for part in str(value or "").split("|") if part]


def _trial_id_for_hit(hit: VectorQueryHit) -> str:
    """Recover the trial id from hit metadata, falling back to the document id."""
    trial_id = str(hit.metadata.get("trial_id") or "")
    if trial_id:
        return trial_id
    return hit.id.split("::", 1)[0]


__all__ = [
    "DISCOVERY_SIGNAL_NOTICE",
    "SIMILARITY_NOTICE",
    "SemanticSearchConfigError",
    "SemanticSearchFilters",
    "SemanticSearchHit",
    "SemanticSearchService",
    "build_semantic_search_response",
    "semantic_search",
]
