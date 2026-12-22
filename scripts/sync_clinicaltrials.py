"""CLI utility to run a ClinicalTrials.gov API v2 synchronization job."""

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
from app.integrations.registries.base import RegistrySearchParams  # noqa: E402
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector  # noqa: E402
from app.models import Base  # noqa: E402
from app.models.enums import RecruitmentStatus  # noqa: E402
from app.services.ingestion_service import IngestionService  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync public clinical trials from ClinicalTrials.gov API v2."
    )
    parser.add_argument("--condition", type=str, default=None, help="Disease/condition query.")
    parser.add_argument(
        "--status",
        dest="statuses",
        action="append",
        default=[],
        choices=[s.value for s in RecruitmentStatus],
        help="Filter by official overall status (repeatable).",
    )
    parser.add_argument("--country", type=str, default=None, help="Country filter (e.g. India).")
    parser.add_argument("--location", type=str, default=None, help="Free-text location filter.")
    parser.add_argument("--query-term", type=str, default=None, help="General search term.")
    parser.add_argument("--page-size", type=int, default=10, help="Studies per API page.")
    parser.add_argument("--max-studies", type=int, default=20, help="Maximum studies to sync.")
    parser.add_argument("--max-pages", type=int, default=3, help="Maximum API pages to fetch.")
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

    search_params = RegistrySearchParams(
        condition=args.condition,
        statuses=tuple(RecruitmentStatus(s) for s in args.statuses),
        country=args.country,
        location=args.location,
        query_term=args.query_term,
        page_size=args.page_size,
        count_total=True,
    )

    with (
        get_session_factory()() as session,
        ClinicalTrialsGovConnector(
            base_url=settings.clinicaltrials_api_base_url,
            timeout_seconds=settings.clinicaltrials_timeout_seconds,
            max_retries=settings.clinicaltrials_max_retries,
            retry_backoff_seconds=settings.clinicaltrials_retry_backoff_seconds,
            user_agent=settings.clinicaltrials_user_agent,
        ) as connector,
    ):
        run = IngestionService(session, connector).sync(
            search_params,
            max_studies=args.max_studies,
            max_pages=args.max_pages,
        )
        print(
            json.dumps(
                {
                    "sync_run_id": run.id,
                    "registry_code": run.registry_code,
                    "status": run.status,
                    "fetched_count": run.fetched_count,
                    "inserted_count": run.inserted_count,
                    "updated_count": run.updated_count,
                    "unchanged_count": run.unchanged_count,
                    "failed_count": run.failed_count,
                    "pages_fetched": run.pages_fetched,
                    "error_message": run.error_message,
                },
                indent=2,
            )
        )
        return 0 if run.status in ("COMPLETED", "COMPLETED_WITH_ERRORS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
