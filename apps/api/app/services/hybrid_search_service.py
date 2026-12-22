"""Hybrid clinical trial retrieval: BM25 + semantic retrieval fused with RRF.

The service independently obtains a **keyword (BM25)** result list and a
**semantic (vector)** result list, then combines them with Reciprocal Rank
Fusion:

    RRF(d) = Σ_i  weight_i / (k + rank_i(d))

where ``k`` (``HYBRID_RRF_K``) is a configurable smoothing constant and
``rank_i(d)`` is the 1-based position of trial ``d`` in retrieval system ``i``.
Raw BM25 and vector similarity scores are **never** treated as directly
comparable — only ranks are fused.

An optional, fully configurable set of **ranking signals** (exact condition
match, title relevance, intervention relevance, registry recruitment status,
geographic relevance and registry data freshness) refines the ordering:

    final_score = rrf_score · (1 + Σ_j weight_j · signal_j)

Ranking is a *retrieval relevance* signal only. It is never a clinical
eligibility assessment, a medical suitability score, a diagnosis, or a treatment
recommendation, and a registry ``recruiting`` status never confirms that any
hospital site actually has an open slot.

If one retrieval component fails (or is disabled), the other still returns
results: the response is marked ``partial`` and the failure is reported rather
than failing the whole search.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.base import utc_now
from app.models.enums import FreshnessStatus, RecruitmentStatus
from app.models.trial import Trial
from app.repositories.trial_repository import TrialRepository
from app.schemas.hybrid import (
    RANKING_NOTICE,
    HybridSearchDiagnostics,
    HybridSearchResponse,
    HybridSearchResult,
    RankingExplanation,
)
from app.services.bm25_index_service import BM25ConfigError, BM25IndexService
from app.services.freshness_service import classify_trial_freshness
from app.services.geo import haversine_km, is_valid_coordinates
from app.services.semantic_search_service import (
    SemanticSearchConfigError,
    SemanticSearchFilters,
    SemanticSearchService,
)
from app.services.trial_service import TrialService

logger = logging.getLogger(__name__)

_SIGNAL_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Registry-status signal values. Deliberately NOT an availability signal: the
# registry status reflects the registry record only and never confirms that a
# hospital site has an open slot. The signal weight defaults to 0 so it has no
# effect unless an operator explicitly opts in.
_STATUS_SIGNAL_VALUE: dict[str, float] = {
    RecruitmentStatus.RECRUITING.value: 1.0,
    RecruitmentStatus.ENROLLING_BY_INVITATION.value: 0.7,
    RecruitmentStatus.NOT_YET_RECRUITING.value: 0.5,
    RecruitmentStatus.ACTIVE_NOT_RECRUITING.value: 0.2,
}

_FRESHNESS_SIGNAL_VALUE: dict[str, float] = {
    FreshnessStatus.FRESH.value: 1.0,
    FreshnessStatus.NEEDS_REVALIDATION.value: 0.5,
    FreshnessStatus.STALE.value: 0.0,
    FreshnessStatus.SOURCE_UNAVAILABLE.value: 0.0,
}


@dataclass(frozen=True)
class HybridSearchFilters:
    """Relevance-aware filters applied consistently across both retrievers.

    The geographic fields (``country``/``state``/``city`` and the explicit
    ``latitude``/``longitude``/``radius_km`` proximity constraint) restrict the
    candidate set to trials that genuinely have a matching site. Distance never
    upgrades a weak clinical/textual match: it is exposed as a ranking signal
    whose weight is configured separately and defaults to zero.
    """

    recruitment_status: str | None = None
    country: str | None = None
    city: str | None = None
    state: str | None = None
    study_phase: str | None = None
    condition: str | None = None
    # Optional explicit proximity constraint (user-supplied coordinates).
    latitude: float | None = None
    longitude: float | None = None
    radius_km: float | None = None

    @property
    def has_proximity(self) -> bool:
        return (
            self.radius_km is not None
            and is_valid_coordinates(self.latitude, self.longitude)
        )


@dataclass(frozen=True)
class HybridCandidate:
    """A fused candidate with its component ranks/scores, signals and explanation."""

    trial: Trial
    bm25_rank: int | None
    bm25_score: float | None
    semantic_rank: int | None
    semantic_similarity: float | None
    rrf_score: float
    signal_boost: float
    final_score: float
    signals: dict[str, float]


@dataclass
class HybridSearchOutcome:
    """Internal result of a hybrid search, including admin diagnostics."""

    query: str
    limit: int
    filters: HybridSearchFilters
    candidates: list[HybridCandidate]
    diagnostics: HybridSearchDiagnostics


@dataclass
class _ComponentRun:
    """Normalized outcome of one retrieval component."""

    name: str
    pairs: list[tuple[str, float]] = field(default_factory=list)
    trials: dict[str, Trial] = field(default_factory=dict)
    status: str = "ok"
    error: str | None = None
    latency_ms: int = 0


class HybridSearchConfigError(RuntimeError):
    """Raised when hybrid search cannot run under the current configuration."""


class HybridSearchService:
    """Fuses BM25 keyword retrieval and semantic retrieval into one ranked list."""

    def __init__(
        self,
        session: Session,
        bm25: BM25IndexService,
        semantic: SemanticSearchService,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.bm25 = bm25
        self.semantic = semantic
        self.settings = settings or get_settings()
        self.trial_repo = TrialRepository(session)

    @classmethod
    def from_settings(
        cls,
        session: Session,
        settings: Settings | None = None,
        *,
        bm25: BM25IndexService | None = None,
        semantic: SemanticSearchService | None = None,
    ) -> HybridSearchService:
        resolved = settings or get_settings()
        return cls(
            session,
            bm25 or BM25IndexService.from_settings(session, resolved),
            semantic or SemanticSearchService.from_settings(session, resolved),
            resolved,
        )

    # ------------------------------------------------------------------
    # Ranking configuration / diagnostics helpers
    # ------------------------------------------------------------------
    def ranking_config(self) -> dict[str, Any]:
        """Return the effective ranking configuration (exposed for diagnostics)."""
        settings = self.settings
        return {
            "rrf_k": settings.hybrid_rrf_k,
            "bm25_weight": settings.hybrid_bm25_weight,
            "semantic_weight": settings.hybrid_semantic_weight,
            "candidate_multiplier": settings.hybrid_candidate_multiplier,
            "default_limit": settings.hybrid_search_default_limit,
            "max_limit": settings.hybrid_search_max_limit,
            "signals_enabled": settings.hybrid_signals_enabled,
            "signal_weights": {
                "condition": settings.hybrid_signal_condition_weight,
                "title": settings.hybrid_signal_title_weight,
                "intervention": settings.hybrid_signal_intervention_weight,
                "recruitment_status": settings.hybrid_signal_recruitment_status_weight,
                "geography": settings.hybrid_signal_geography_weight,
                "distance": settings.hybrid_signal_distance_weight,
                "freshness": settings.hybrid_signal_freshness_weight,
            },
            "bm25_enabled": settings.bm25_enabled,
            "bm25_k1": settings.bm25_k1,
            "bm25_b": settings.bm25_b,
            "semantic_search_enabled": settings.semantic_search_enabled,
        }

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------
    def search(
        self,
        query: str,
        *,
        limit: int | None = None,
        filters: HybridSearchFilters | None = None,
    ) -> HybridSearchOutcome:
        """Run both retrievers, fuse with RRF, apply signals, and rank."""
        if not self.settings.hybrid_search_enabled:
            raise HybridSearchConfigError(
                "Hybrid search is disabled (HYBRID_SEARCH_ENABLED=false)."
            )
        text = (query or "").strip()
        resolved_filters = filters or HybridSearchFilters()
        resolved_limit = limit or self.settings.hybrid_search_default_limit
        resolved_limit = max(1, min(resolved_limit, self.settings.hybrid_search_max_limit))

        if not text:
            return HybridSearchOutcome(
                query=query,
                limit=resolved_limit,
                filters=resolved_filters,
                candidates=[],
                diagnostics=self._empty_diagnostics(query, resolved_filters),
            )

        candidate_limit = resolved_limit * self.settings.hybrid_candidate_multiplier
        started = time.perf_counter()
        bm25_run = self._run_bm25(text, candidate_limit, resolved_filters)
        semantic_run = self._run_semantic(text, candidate_limit, resolved_filters)
        total_ms = int((time.perf_counter() - started) * 1000)

        bm25_ranks = {trial_id: index + 1 for index, (trial_id, _) in enumerate(bm25_run.pairs)}
        semantic_ranks = {
            trial_id: index + 1 for index, (trial_id, _) in enumerate(semantic_run.pairs)
        }
        bm25_scores = {trial_id: score for trial_id, score in bm25_run.pairs}
        semantic_scores = {trial_id: score for trial_id, score in semantic_run.pairs}

        seen: list[str] = []
        seen_set: set[str] = set()
        for trial_id, _ in bm25_run.pairs + semantic_run.pairs:
            if trial_id not in seen_set:
                seen_set.add(trial_id)
                seen.append(trial_id)
        combined_count = len(seen)
        duplicates_removed = (len(bm25_run.pairs) + len(semantic_run.pairs)) - combined_count

        trials = dict(semantic_run.trials)
        missing = [trial_id for trial_id in seen if trial_id not in trials]
        if missing:
            for trial in self.trial_repo.get_many_by_ids(missing):
                trials[trial.id] = trial
        resolved_missing = [trial_id for trial_id in seen if trial_id not in trials]

        candidates: list[HybridCandidate] = []
        filtered_out = 0
        for trial_id in seen:
            trial = trials.get(trial_id)
            if trial is None:
                continue
            if not _passes_filters(trial, resolved_filters):
                filtered_out += 1
                continue
            candidates.append(
                self._score_candidate(
                    trial,
                    query_tokens=_signal_tokens(text),
                    filters=resolved_filters,
                    bm25_rank=bm25_ranks.get(trial_id),
                    bm25_score=bm25_scores.get(trial_id),
                    semantic_rank=semantic_ranks.get(trial_id),
                    semantic_similarity=semantic_scores.get(trial_id),
                )
            )

        candidates.sort(
            key=lambda candidate: (
                -candidate.final_score,
                -candidate.rrf_score,
                _best_rank(candidate),
                candidate.trial.id,
            )
        )
        ranked = candidates[:resolved_limit]

        diagnostics = self._build_diagnostics(
            query=query,
            filters=resolved_filters,
            bm25_run=bm25_run,
            semantic_run=semantic_run,
            combined_count=combined_count,
            duplicates_removed=duplicates_removed,
            filtered_out=filtered_out,
            returned_count=len(ranked),
            total_latency_ms=total_ms,
            missing_records=len(resolved_missing),
        )
        return HybridSearchOutcome(
            query=query,
            limit=resolved_limit,
            filters=resolved_filters,
            candidates=ranked,
            diagnostics=diagnostics,
        )

    # ------------------------------------------------------------------
    # Component execution
    # ------------------------------------------------------------------
    def _run_bm25(
        self, text: str, candidate_limit: int, filters: HybridSearchFilters
    ) -> _ComponentRun:
        run = _ComponentRun(name="bm25")
        started = time.perf_counter()
        try:
            hits = self.bm25.search(
                text,
                limit=candidate_limit,
                recruitment_status=filters.recruitment_status,
                country=filters.country,
                study_phase=filters.study_phase,
                condition=filters.condition,
            )
        except BM25ConfigError as exc:
            run.status = "disabled"
            run.error = str(exc)
            logger.info("BM25 retrieval unavailable during hybrid search: %s", exc)
        except Exception as exc:  # a keyword failure must not fail the whole search
            run.status = "failed"
            run.error = str(exc)
            logger.exception("BM25 retrieval failed during hybrid search.")
        else:
            run.pairs = [
                (hit.trial_id, float(hit.score)) for hit in hits if getattr(hit, "trial_id", None)
            ]
        run.latency_ms = int((time.perf_counter() - started) * 1000)
        return run

    def _run_semantic(
        self, text: str, candidate_limit: int, filters: HybridSearchFilters
    ) -> _ComponentRun:
        run = _ComponentRun(name="semantic")
        started = time.perf_counter()
        semantic_filters = SemanticSearchFilters(
            recruitment_status=filters.recruitment_status,
            country=filters.country,
            study_phase=filters.study_phase,
            condition=filters.condition,
        )
        try:
            hits = self.semantic.search(text, limit=candidate_limit, filters=semantic_filters)
        except SemanticSearchConfigError as exc:
            run.status = "disabled"
            run.error = str(exc)
            logger.info("Semantic retrieval unavailable during hybrid search: %s", exc)
        except Exception as exc:  # a vector failure must not fail the whole search
            run.status = "failed"
            run.error = str(exc)
            logger.exception("Semantic retrieval failed during hybrid search.")
        else:
            pairs: list[tuple[str, float]] = []
            for hit in hits:
                trial = hit.trial
                pairs.append((trial.id, float(hit.score)))
                run.trials[trial.id] = trial
            run.pairs = pairs
        run.latency_ms = int((time.perf_counter() - started) * 1000)
        return run

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------
    def _score_candidate(
        self,
        trial: Trial,
        *,
        query_tokens: set[str],
        filters: HybridSearchFilters,
        bm25_rank: int | None,
        bm25_score: float | None,
        semantic_rank: int | None,
        semantic_similarity: float | None,
    ) -> HybridCandidate:
        settings = self.settings
        rrf_score = 0.0
        if bm25_rank is not None:
            rrf_score += settings.hybrid_bm25_weight / (settings.hybrid_rrf_k + bm25_rank)
        if semantic_rank is not None:
            rrf_score += settings.hybrid_semantic_weight / (settings.hybrid_rrf_k + semantic_rank)

        signals = self._signals(trial, query_tokens=query_tokens, filters=filters)
        signal_boost = sum(signals.values())
        final_score = rrf_score * (1.0 + signal_boost)

        return HybridCandidate(
            trial=trial,
            bm25_rank=bm25_rank,
            bm25_score=bm25_score,
            semantic_rank=semantic_rank,
            semantic_similarity=semantic_similarity,
            rrf_score=rrf_score,
            signal_boost=signal_boost,
            final_score=final_score,
            signals=signals,
        )

    def _signals(
        self,
        trial: Trial,
        *,
        query_tokens: set[str],
        filters: HybridSearchFilters,
    ) -> dict[str, float]:
        """Return the weighted ranking signals that fired (contribution > 0)."""
        if not self.settings.hybrid_signals_enabled:
            return {}
        weights = self.ranking_config()["signal_weights"]

        values = {
            "condition": _condition_value(trial, query_tokens),
            "title": _overlap_ratio(query_tokens, _signal_tokens(trial.official_title)),
            "intervention": _intervention_value(trial, query_tokens),
            "recruitment_status": _STATUS_SIGNAL_VALUE.get(trial.recruitment_status, 0.0),
            "geography": _geography_value(trial, filters),
            "distance": _distance_value(trial, filters),
            "freshness": self._freshness_value(trial),
        }
        return {
            name: round(weights[name] * value, 6)
            for name, value in values.items()
            if value > 0.0 and weights.get(name, 0.0) > 0.0
        }

    def _freshness_value(self, trial: Trial) -> float:
        status = classify_trial_freshness(
            trial,
            now=utc_now(),
            source_available=True,
            fresh_days=self.settings.freshness_fresh_days,
            revalidation_days=self.settings.freshness_revalidation_days,
        )
        return _FRESHNESS_SIGNAL_VALUE.get(status.value, 0.0)

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------
    def _build_diagnostics(
        self,
        *,
        query: str,
        filters: HybridSearchFilters,
        bm25_run: _ComponentRun,
        semantic_run: _ComponentRun,
        combined_count: int,
        duplicates_removed: int,
        filtered_out: int,
        returned_count: int,
        total_latency_ms: int,
        missing_records: int,
    ) -> HybridSearchDiagnostics:
        component_status = {"bm25": bm25_run.status, "semantic": semantic_run.status}
        failed = [name for name, status in component_status.items() if status != "ok"]
        notices: list[str] = []
        for run in (bm25_run, semantic_run):
            if run.status == "failed":
                notices.append(f"{run.name} retrieval failed: {run.error}")
            elif run.status == "disabled":
                notices.append(f"{run.name} retrieval disabled: {run.error}")
        if missing_records:
            notices.append(
                f"{missing_records} retrieved trial record(s) no longer exist in PostgreSQL "
                "and were skipped."
            )
        return HybridSearchDiagnostics(
            query=query,
            bm25_result_count=len(bm25_run.pairs),
            semantic_result_count=len(semantic_run.pairs),
            combined_result_count=combined_count,
            duplicates_removed=duplicates_removed,
            filtered_out_count=filtered_out,
            returned_count=returned_count,
            retrieval_latency_ms={
                "bm25": bm25_run.latency_ms,
                "semantic": semantic_run.latency_ms,
                "total": total_latency_ms,
            },
            ranking_config=self.ranking_config(),
            failed_components=failed,
            component_status=component_status,
            partial=bool(failed),
            notices=notices,
        )

    def _empty_diagnostics(
        self, query: str, filters: HybridSearchFilters
    ) -> HybridSearchDiagnostics:
        return HybridSearchDiagnostics(
            query=query,
            bm25_result_count=0,
            semantic_result_count=0,
            combined_result_count=0,
            duplicates_removed=0,
            filtered_out_count=0,
            returned_count=0,
            retrieval_latency_ms={"bm25": 0, "semantic": 0, "total": 0},
            ranking_config=self.ranking_config(),
            failed_components=[],
            component_status={"bm25": "ok", "semantic": "ok"},
            partial=False,
            notices=["Empty query: no retrieval was performed."],
        )


# ----------------------------------------------------------------------
# Signal helpers
# ----------------------------------------------------------------------
def _signal_tokens(text: object) -> set[str]:
    return set(_SIGNAL_TOKEN_RE.findall(str(text or "").lower()))


def _overlap_ratio(query_tokens: set[str], target_tokens: set[str]) -> float:
    if not query_tokens or not target_tokens:
        return 0.0
    return min(1.0, len(query_tokens & target_tokens) / len(query_tokens))


def _condition_value(trial: Trial, query_tokens: set[str]) -> float:
    """1.0 for an exact/phrase condition match, else query-token overlap."""
    conditions = list(trial.conditions or [])
    if not conditions:
        return 0.0
    query_phrase = " ".join(sorted(query_tokens))
    union: set[str] = set()
    for condition in conditions:
        condition_tokens = _signal_tokens(condition)
        union |= condition_tokens
        phrase = " ".join(sorted(condition_tokens))
        if query_phrase and (
            phrase == query_phrase or phrase in query_phrase or query_phrase in phrase
        ):
            return 1.0
    return _overlap_ratio(query_tokens, union)


def _intervention_value(trial: Trial, query_tokens: set[str]) -> float:
    tokens: set[str] = set()
    for intervention in trial.interventions or []:
        if isinstance(intervention, dict):
            tokens |= _signal_tokens(intervention.get("name"))
            tokens |= _signal_tokens(intervention.get("description"))
        else:
            tokens |= _signal_tokens(intervention)
    return _overlap_ratio(query_tokens, tokens)


def _geography_value(trial: Trial, filters: HybridSearchFilters) -> float:
    """Fraction of the trial's sites matching an explicitly requested geography."""
    if not (filters.country or filters.city or filters.state):
        return 0.0
    locations = list(trial.locations)
    if not locations:
        return 0.0
    matches = sum(1 for location in locations if _location_matches(location, filters))
    return matches / len(locations)


def _min_distance_km(trial: Trial, latitude: float | None, longitude: float | None) -> float | None:
    """Nearest known site distance to the user's coordinates, or None if unknown."""
    if not is_valid_coordinates(latitude, longitude):
        return None
    best: float | None = None
    for location in trial.locations:
        if not is_valid_coordinates(location.latitude, location.longitude):
            continue
        distance = haversine_km(
            float(latitude), float(longitude), float(location.latitude), float(location.longitude)
        )
        if best is None or distance < best:
            best = distance
    return best


def _distance_value(trial: Trial, filters: HybridSearchFilters) -> float:
    """A 0..1 proximity signal: 1 at the search point, 0 at the radius edge.

    This is a *relevance* signal only and its weight defaults to zero, so
    proximity can never override clinical/textual relevance.
    """
    if not filters.has_proximity or not filters.radius_km:
        return 0.0
    distance = _min_distance_km(trial, filters.latitude, filters.longitude)
    if distance is None:
        return 0.0
    return max(0.0, min(1.0, 1.0 - distance / filters.radius_km))


def _location_matches(location: object, filters: HybridSearchFilters) -> bool:
    if filters.country:
        if filters.country.lower() not in str(getattr(location, "country", "") or "").lower():
            return False
    if filters.state:
        if filters.state.lower() not in str(getattr(location, "state", "") or "").lower():
            return False
    if filters.city:
        if filters.city.lower() not in str(getattr(location, "city", "") or "").lower():
            return False
    return True


def _passes_filters(trial: Trial, filters: HybridSearchFilters) -> bool:
    """Authoritative, retriever-independent filter applied to resolved trials."""
    if filters.recruitment_status and trial.recruitment_status != filters.recruitment_status:
        return False
    if filters.study_phase:
        if filters.study_phase.lower() not in str(trial.study_phase or "").lower():
            return False
    if filters.condition:
        needle = filters.condition.lower()
        if not any(needle in str(value or "").lower() for value in (trial.conditions or [])):
            return False
    if filters.country or filters.city or filters.state:
        if not any(_location_matches(location, filters) for location in trial.locations):
            return False
    if filters.has_proximity:
        # An explicit proximity constraint requires the trial to have a site
        # within the radius. Trials without known coordinates cannot be confirmed
        # to be in range and are excluded rather than assumed near.
        distance = _min_distance_km(trial, filters.latitude, filters.longitude)
        if distance is None or distance > float(filters.radius_km):
            return False
    return True


def _best_rank(candidate: HybridCandidate) -> int:
    ranks = [rank for rank in (candidate.bm25_rank, candidate.semantic_rank) if rank is not None]
    return min(ranks) if ranks else 0


# ----------------------------------------------------------------------
# Response mapping
# ----------------------------------------------------------------------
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


def _applied_filters(filters: HybridSearchFilters) -> dict[str, str]:
    applied: dict[str, str] = {}
    if filters.recruitment_status:
        applied["recruitment_status"] = filters.recruitment_status
    if filters.country:
        applied["country"] = filters.country
    if filters.state:
        applied["state"] = filters.state
    if filters.city:
        applied["city"] = filters.city
    if filters.study_phase:
        applied["phase"] = filters.study_phase
    if filters.condition:
        applied["condition"] = filters.condition
    if filters.has_proximity:
        # The user's exact coordinates are deliberately not echoed back; only the
        # radius and the fact that a proximity filter applied are reported.
        applied["radius_km"] = str(filters.radius_km)
        applied["proximity"] = "true"
    return applied


def _explanation(candidate: HybridCandidate) -> RankingExplanation:
    matched_by: list[str] = []
    if candidate.bm25_rank is not None:
        matched_by.append("bm25")
    if candidate.semantic_rank is not None:
        matched_by.append("semantic")

    parts: list[str] = []
    if candidate.bm25_rank is not None:
        parts.append(f"keyword (BM25) rank {candidate.bm25_rank}")
    if candidate.semantic_rank is not None:
        parts.append(f"semantic rank {candidate.semantic_rank}")
    summary = "Matched by " + " and ".join(matched_by or ["no retriever"])
    if parts:
        summary += " (" + ", ".join(parts) + ")"
    summary += f"; RRF {round(candidate.rrf_score, 6)}"
    if candidate.signals:
        fired = ", ".join(f"{name} +{value}" for name, value in sorted(candidate.signals.items()))
        summary += f"; ranking signals {fired}"
        if "recruitment_status" in candidate.signals:
            summary += " (registry status only - hospital site availability remains UNVERIFIED)"
    else:
        summary += "; no ranking signals fired"
    summary += "."

    return RankingExplanation(
        matched_by=matched_by,
        bm25_rank=candidate.bm25_rank,
        semantic_rank=candidate.semantic_rank,
        rrf_score=round(candidate.rrf_score, 6),
        signal_boost=round(candidate.signal_boost, 6),
        signals={name: round(value, 6) for name, value in sorted(candidate.signals.items())},
        summary=summary,
    )


def build_hybrid_search_result(
    candidate: HybridCandidate,
    *,
    trial_service: TrialService,
    filters: HybridSearchFilters | None = None,
) -> HybridSearchResult:
    """Map a fused candidate to the public hybrid result schema."""
    trial = candidate.trial
    distance_km: float | None = None
    if filters is not None and filters.has_proximity:
        measured = _min_distance_km(trial, filters.latitude, filters.longitude)
        distance_km = round(measured, 3) if measured is not None else None
    return HybridSearchResult(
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
        distance_km=distance_km,
        final_score=round(candidate.final_score, 6),
        rrf_score=round(candidate.rrf_score, 6),
        signal_boost=round(candidate.signal_boost, 6),
        bm25_rank=candidate.bm25_rank,
        bm25_score=round(candidate.bm25_score, 6) if candidate.bm25_score is not None else None,
        semantic_rank=candidate.semantic_rank,
        semantic_similarity=(
            round(candidate.semantic_similarity, 6)
            if candidate.semantic_similarity is not None
            else None
        ),
        ranking_explanation=_explanation(candidate),
        freshness=trial_service.freshness_for(trial),
    )


def build_hybrid_search_response(
    outcome: HybridSearchOutcome,
    *,
    trial_service: TrialService,
) -> HybridSearchResponse:
    """Map a hybrid outcome to the public response envelope."""
    results = [
        build_hybrid_search_result(
            candidate, trial_service=trial_service, filters=outcome.filters
        )
        for candidate in outcome.candidates
    ]
    return HybridSearchResponse(
        query=outcome.query,
        limit=outcome.limit,
        total=len(results),
        results=results,
        applied_filters=_applied_filters(outcome.filters),
        partial=outcome.diagnostics.partial,
        component_status=dict(outcome.diagnostics.component_status),
        ranking_notice=RANKING_NOTICE,
    )


__all__ = [
    "RANKING_NOTICE",
    "HybridCandidate",
    "HybridSearchConfigError",
    "HybridSearchFilters",
    "HybridSearchOutcome",
    "HybridSearchService",
    "build_hybrid_search_response",
    "build_hybrid_search_result",
]
