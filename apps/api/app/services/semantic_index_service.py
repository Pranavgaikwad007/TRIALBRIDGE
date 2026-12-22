"""Semantic indexing service: embeds trial documents into the vector store.

Modular by design so registry synchronization and vector indexing stay
independent: a failure here is recorded and recoverable and never corrupts the
authoritative registry data in PostgreSQL. Indexing is idempotent — unchanged
document content is skipped via content hashes, and vectors are keyed by a stable
document id so duplicates are impossible.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.vector_store import (
    VectorRecord,
    VectorStore,
    get_vector_store,
)
from app.models.enums import IndexRecordStatus, IndexRunStatus, SyncTrigger
from app.models.semantic_index import SemanticIndexRun, TrialIndexRecord
from app.models.trial import Trial
from app.repositories.semantic_index_repository import SemanticIndexRepository
from app.services.embedding_service import (
    EmbeddingModel,
    EmbeddingModelInfo,
    get_embedding_model,
)
from app.services.trial_document_service import TrialDocument, build_documents

logger = logging.getLogger(__name__)


@dataclass
class IndexOutcome:
    """Per-trial indexing result (indexed / skipped / failed document counts)."""

    trial_id: str
    indexed: int = 0
    skipped: int = 0
    failed: int = 0

    @property
    def total(self) -> int:
        return self.indexed + self.skipped + self.failed


class SemanticIndexService:
    """Builds, embeds, and stores searchable trial documents."""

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
        self.repo = SemanticIndexRepository(session)

    @classmethod
    def from_settings(
        cls,
        session: Session,
        settings: Settings | None = None,
        *,
        model: EmbeddingModel | None = None,
        store: VectorStore | None = None,
    ) -> SemanticIndexService:
        resolved = settings or get_settings()
        return cls(
            session,
            model or get_embedding_model(resolved),
            store or get_vector_store(resolved),
            resolved,
        )

    # ------------------------------------------------------------------
    # Single trial (used by the registry sync hook and admin endpoints)
    # ------------------------------------------------------------------
    def index_trial(
        self,
        trial: Trial,
        *,
        run_id: str | None = None,
        force: bool = False,
    ) -> IndexOutcome:
        """Index (or refresh) the searchable documents for one trial."""
        documents = build_documents(trial)
        return self._index_documents(trial, documents, run_id=run_id, force=force)

    def _is_current(
        self,
        record: TrialIndexRecord | None,
        document: TrialDocument,
        info: EmbeddingModelInfo,
    ) -> bool:
        return (
            record is not None
            and record.status == IndexRecordStatus.INDEXED.value
            and record.content_hash == document.content_hash
            and record.embedding_model == info.model_name
            and record.embedding_dimension == info.dimension
        )

    def _index_documents(
        self,
        trial: Trial,
        documents: list[TrialDocument],
        *,
        run_id: str | None,
        force: bool,
    ) -> IndexOutcome:
        info = self.model.info
        outcome = IndexOutcome(trial_id=trial.id)
        pending: list[TrialDocument] = []

        for document in documents:
            if force:
                pending.append(document)
                continue
            if self._is_current(self.repo.get_record(document.document_id), document, info):
                outcome.skipped += 1
            else:
                pending.append(document)

        if not pending:
            return outcome

        try:
            vectors = self.model.encode([document.text for document in pending])
        except Exception as exc:  # embedding failure is recoverable, never fatal
            logger.warning("Embedding failed for trial %s: %s", trial.id, exc)
            self._record_failures(pending, info, run_id, str(exc))
            outcome.failed += len(pending)
            return outcome

        try:
            self.store.upsert(
                [
                    VectorRecord(
                        id=document.document_id,
                        embedding=vector,
                        text=document.text,
                        metadata=document.metadata,
                    )
                    for document, vector in zip(pending, vectors, strict=False)
                ]
            )
        except Exception as exc:  # vector store failure is recoverable
            logger.warning("Vector upsert failed for trial %s: %s", trial.id, exc)
            self._record_failures(pending, info, run_id, str(exc))
            outcome.failed += len(pending)
            return outcome

        for document in pending:
            self.repo.upsert_record(
                trial_id=trial.id,
                document_id=document.document_id,
                document_variant=document.variant.value,
                content_hash=document.content_hash,
                embedding_provider=info.provider,
                embedding_model=info.model_name,
                embedding_model_version=info.model_version,
                embedding_dimension=info.dimension,
                status=IndexRecordStatus.INDEXED,
                index_run_id=run_id,
            )
            outcome.indexed += 1
        return outcome

    def _record_failures(
        self,
        documents: list[TrialDocument],
        info: EmbeddingModelInfo,
        run_id: str | None,
        error: str,
    ) -> None:
        for document in documents:
            self.repo.upsert_record(
                trial_id=document.trial_id,
                document_id=document.document_id,
                document_variant=document.variant.value,
                content_hash=document.content_hash,
                embedding_provider=info.provider,
                embedding_model=info.model_name,
                embedding_model_version=info.model_version,
                embedding_dimension=info.dimension,
                status=IndexRecordStatus.FAILED,
                index_run_id=run_id,
                last_error=error,
            )

    # ------------------------------------------------------------------
    # Full / partial re-indexing
    # ------------------------------------------------------------------
    def run_index(
        self,
        *,
        trials: list[Trial] | None = None,
        trigger: SyncTrigger = SyncTrigger.MANUAL,
        rebuild: bool = False,
        prune: bool = True,
        limit: int | None = None,
    ) -> SemanticIndexRun:
        """(Re-)index trials and record an auditable run.

        When ``trials`` is omitted every stored trial is indexed and (optionally)
        stale vectors are pruned. A changed embedding model automatically triggers
        a rebuild so stored vectors are never queried with a mismatched dimension.
        """
        info = self.model.info
        is_full_scan = trials is None
        # Only a full scan may auto-rebuild on a model change: an incremental pass
        # over a subset of trials must never wipe vectors belonging to the rest.
        rebuild = rebuild or (is_full_scan and self._model_changed(info))

        run = self.repo.start_run(
            trigger=trigger,
            embedding_provider=info.provider,
            embedding_model=info.model_name,
            embedding_model_version=info.model_version,
            embedding_dimension=info.dimension,
        )
        self.session.commit()
        run_id = run.id

        if rebuild:
            self.store.reset()
            self.repo.delete_records(sorted(self.repo.list_all_document_ids()))
            self.session.commit()

        trial_list = (
            trials if trials is not None else self.repo.list_trials_for_indexing(limit=limit)
        )

        indexed = skipped = failed = 0
        total_documents = 0
        valid_document_ids: set[str] = set()

        try:
            for trial in trial_list:
                documents = build_documents(trial)
                total_documents += len(documents)
                valid_document_ids.update(document.document_id for document in documents)
                outcome = self._index_documents(trial, documents, run_id=run_id, force=rebuild)
                indexed += outcome.indexed
                skipped += outcome.skipped
                failed += outcome.failed
                self.session.commit()

            stale_removed = 0
            if prune and is_full_scan:
                stale_removed = self._prune_stale(valid_document_ids)
                self.session.commit()

            run = self.session.get(SemanticIndexRun, run_id)
            assert run is not None
            run.total_trials = len(trial_list)
            run.total_documents = total_documents
            run.indexed_count = indexed
            run.skipped_count = skipped
            run.failed_count = failed
            run.stale_removed_count = stale_removed
            status = IndexRunStatus.COMPLETED_WITH_ERRORS if failed else IndexRunStatus.COMPLETED
            error_summary = f"{failed} document(s) failed to embed or store." if failed else None
            self.repo.complete_run(run, status=status, error_message=error_summary)
            self.session.commit()
            logger.info(
                "Semantic index run %s: status=%s indexed=%d skipped=%d failed=%d stale_removed=%d",
                run.id,
                run.status,
                indexed,
                skipped,
                failed,
                stale_removed,
            )
            return run
        except Exception as exc:
            self.session.rollback()
            failed_run = self.session.get(SemanticIndexRun, run_id)
            if failed_run is not None:
                failed_run.total_trials = len(trial_list)
                failed_run.total_documents = total_documents
                failed_run.indexed_count = indexed
                failed_run.skipped_count = skipped
                failed_run.failed_count = failed
                self.repo.complete_run(
                    failed_run, status=IndexRunStatus.FAILED, error_message=str(exc)
                )
                self.session.commit()
            raise

    def _model_changed(self, info: EmbeddingModelInfo) -> bool:
        previous = self.repo.get_latest_run()
        if previous is None:
            return False
        return previous.embedding_model is not None and (
            previous.embedding_model != info.model_name
            or previous.embedding_dimension != info.dimension
        )

    def _prune_stale(self, valid_document_ids: set[str]) -> int:
        """Remove vectors that no longer correspond to any indexable document."""
        store_ids = set(self.store.list_ids())
        stale = sorted(store_ids - valid_document_ids)
        if stale:
            self.store.delete(stale)
            self.repo.delete_records(stale)
            logger.info("Pruned %d stale vector(s) from the semantic index.", len(stale))
        return len(stale)


__all__ = ["IndexOutcome", "SemanticIndexService"]
