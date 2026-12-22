"""CLI utility to (re-)index clinical trials into the semantic vector store.

PostgreSQL remains the authoritative source of truth; this command only (re)builds
the derived vector index. Unchanged documents are skipped via content hashes.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "apps" / "api"
sys.path.insert(0, str(API_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_engine, get_session_factory  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.models import Base  # noqa: E402
from app.models.enums import SyncTrigger  # noqa: E402
from app.repositories.semantic_index_repository import SemanticIndexRepository  # noqa: E402
from app.services.semantic_index_service import SemanticIndexService  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Index or re-index clinical trials into the semantic vector store."
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Wipe stored vectors and re-embed every document from scratch.",
    )
    parser.add_argument(
        "--no-prune",
        action="store_true",
        help="Do not remove vectors that no longer correspond to any trial document.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on the number of trials processed in this run.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Only print the current semantic index status; do not index.",
    )
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Create database tables directly if migrations have not been run yet.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    if args.create_tables:
        Base.metadata.create_all(bind=get_engine())

    with get_session_factory()() as session:
        if args.status:
            service = SemanticIndexService.from_settings(session, settings)
            repo = SemanticIndexRepository(session)
            latest = repo.get_latest_run()
            print(
                json.dumps(
                    {
                        "enabled": settings.semantic_search_enabled,
                        "embedding_provider": service.model.info.provider,
                        "embedding_model": service.model.info.model_name,
                        "embedding_dimension": service.model.info.dimension,
                        "indexed_documents": service.store.count(),
                        "records_by_status": repo.count_by_status(),
                        "latest_run_id": latest.id if latest else None,
                    },
                    indent=2,
                )
            )
            return 0

        service = SemanticIndexService.from_settings(session, settings)
        run = service.run_index(
            trigger=SyncTrigger.CLI,
            rebuild=args.rebuild,
            prune=not args.no_prune,
            limit=args.limit,
        )
        print(
            json.dumps(
                {
                    "index_run_id": run.id,
                    "status": run.status,
                    "embedding_provider": run.embedding_provider,
                    "embedding_model": run.embedding_model,
                    "embedding_dimension": run.embedding_dimension,
                    "total_trials": run.total_trials,
                    "total_documents": run.total_documents,
                    "indexed_count": run.indexed_count,
                    "skipped_count": run.skipped_count,
                    "failed_count": run.failed_count,
                    "stale_removed_count": run.stale_removed_count,
                    "error_message": run.error_message,
                },
                indent=2,
            )
        )
        return 0 if run.status in ("COMPLETED", "COMPLETED_WITH_ERRORS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
