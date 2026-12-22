"""BM25 keyword retrieval service: builds the keyword index from trials.

Mirrors the semantic indexing/retrieval split for the keyword channel:

- :meth:`BM25IndexService.rebuild` / :meth:`index_trials` build and refresh the
  keyword index from the **authoritative PostgreSQL trials**, reusing the same
  trial document variants as the semantic index (title, summary, description,
  conditions, interventions, keywords and eligibility criteria). Document ids are
  stable (``"{trial_id}::{variant}"``), so re-indexing is idempotent and
  duplicate or obsolete documents are impossible.
- :meth:`BM25IndexService.search` returns trial-level keyword hits whose scores
  are raw Okapi BM25 values. BM25 scores are **not** comparable to vector
  similarity scores and are never surfaced as a clinical judgement.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.bm25 import (
    BM25Document,
    BM25Index,
    get_bm25_index,
)
from app.models.enums import DocumentVariant
from app.models.trial import Trial
from app.repositories.semantic_index_repository import SemanticIndexRepository
from app.services.trial_document_service import build_documents

logger = logging.getLogger(__name__)


@dataclass
class BM25IndexStats:
    """Outcome of a keyword indexing pass."""

    trials_indexed: int = 0
    documents_indexed: int = 0


@dataclass(frozen=True)
class BM25SearchHit:
    """A trial-level keyword hit with its raw BM25 score."""

    trial_id: str
    score: float


class BM25ConfigError(RuntimeError):
    """Raised when keyword retrieval cannot run under the current configuration."""


class BM25IndexService:
    """Builds the keyword index from trials and retrieves trials by keywords."""

    def __init__(
        self,
        session: Session,
        index: BM25Index,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.index = index
        self.settings = settings or get_settings()
        # Reused because it returns every stored trial with locations eagerly
        # loaded — the same authoritative source both derived indexes build from.
        self.repo = SemanticIndexRepository(session)
        self._built = False

    @classmethod
    def from_settings(
        cls,
        session: Session,
        settings: Settings | None = None,
        *,
        index: BM25Index | None = None,
    ) -> BM25IndexService:
        resolved = settings or get_settings()
        return cls(session, index or get_bm25_index(resolved), resolved)

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------
    def index_trials(self, trials: list[Trial]) -> int:
        """Upsert the keyword documents for the given trials.

        Existing documents for each trial that no longer correspond to a
        non-empty variant are removed, so a trial whose eligibility text is
        cleared does not leave a stale keyword document behind.
        """
        documents: list[BM25Document] = []
        for trial in trials:
            built = build_documents(trial)
            new_ids = {document.document_id for document in built}
            stale = [
                f"{trial.id}::{variant.value}"
                for variant in DocumentVariant
                if f"{trial.id}::{variant.value}" not in new_ids
            ]
            if stale:
                self.index.delete(stale)
            documents.extend(
                BM25Document(
                    id=document.document_id,
                    trial_id=document.trial_id,
                    text=document.text,
                    metadata=document.metadata,
                )
                for document in built
            )
        return self.index.index(documents)

    def rebuild(
        self,
        *,
        trials: list[Trial] | None = None,
        limit: int | None = None,
    ) -> BM25IndexStats:
        """Rebuild the keyword index from scratch over the given (or all) trials."""
        self.index.reset()
        trial_list = (
            trials if trials is not None else self.repo.list_trials_for_indexing(limit=limit)
        )
        documents_indexed = self.index_trials(trial_list)
        self._built = True
        logger.info(
            "BM25 keyword index rebuilt: trials=%d documents=%d",
            len(trial_list),
            documents_indexed,
        )
        return BM25IndexStats(
            trials_indexed=len(trial_list),
            documents_indexed=documents_indexed,
        )

    def ensure_index(self) -> None:
        """Build the keyword index from PostgreSQL on first use (e.g. after restart)."""
        if self._built:
            return
        self._built = True
        if self.index.count() == 0:
            self.rebuild()

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------
    def search(
        self,
        query: str,
        *,
        limit: int | None = None,
        recruitment_status: str | None = None,
        country: str | None = None,
        study_phase: str | None = None,
        condition: str | None = None,
    ) -> list[BM25SearchHit]:
        """Return trial-level keyword hits for ``query``, best score per trial."""
        if not self.settings.bm25_enabled:
            raise BM25ConfigError("Keyword (BM25) retrieval is disabled (BM25_ENABLED=false).")
        text = (query or "").strip()
        if not text:
            return []

        self.ensure_index()
        resolved_limit = limit or self.settings.hybrid_search_default_limit
        resolved_limit = max(1, min(resolved_limit, self.settings.hybrid_search_max_limit))
        candidate_limit = resolved_limit * self.settings.hybrid_candidate_multiplier

        where: dict[str, object] = {}
        if recruitment_status:
            where["recruitment_status"] = recruitment_status
        hits = self.index.query(text, limit=candidate_limit, where=where or None)

        best: dict[str, float] = {}
        order: list[str] = []
        for hit in hits:
            if not _passes_post_filters(
                hit.metadata,
                country=country,
                study_phase=study_phase,
                condition=condition,
            ):
                continue
            trial_id = hit.trial_id or hit.id.split("::", 1)[0]
            if not trial_id:
                continue
            if trial_id not in best:
                best[trial_id] = hit.score
                order.append(trial_id)
            elif hit.score > best[trial_id]:
                best[trial_id] = hit.score

        results = [BM25SearchHit(trial_id=trial_id, score=best[trial_id]) for trial_id in order]
        results.sort(key=lambda item: (-item.score, item.trial_id))
        return results[:resolved_limit]


def _split_csv(value: object) -> list[str]:
    return [part for part in str(value or "").split("|") if part]


def _passes_post_filters(
    metadata: dict[str, object],
    *,
    country: str | None,
    study_phase: str | None,
    condition: str | None,
) -> bool:
    """Multi-valued filters applied after keyword retrieval (country/phase/condition)."""
    if country:
        needle = country.lower()
        if not any(needle in value.lower() for value in _split_csv(metadata.get("countries_csv"))):
            return False
    if condition:
        needle = condition.lower()
        if not any(needle in value.lower() for value in _split_csv(metadata.get("conditions_csv"))):
            return False
    if study_phase:
        phase = str(metadata.get("study_phase") or "").lower()
        if study_phase.lower() not in phase:
            return False
    return True


__all__ = [
    "BM25ConfigError",
    "BM25IndexService",
    "BM25IndexStats",
    "BM25SearchHit",
]
