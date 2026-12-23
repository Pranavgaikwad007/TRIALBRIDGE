"""Controlled, read-only ClinicalTrials.gov API v2 staging smoke test (Phase 15).

Usage:
    python scripts/smoke_test_clinicaltrials.py --condition "Type 2 Diabetes" --limit 2

Does NOT modify the local database. Never scrapes CTRI or WHO ICTRP.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.core.config import get_settings
from app.integrations.registries.base import RegistrySearchParams
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector


def main() -> int:
    parser = argparse.ArgumentParser(description="ClinicalTrials.gov API v2 smoke test")
    parser.add_argument("--condition", default="Type 2 Diabetes")
    parser.add_argument("--country", default="India")
    parser.add_argument("--limit", type=int, default=2)
    args = parser.parse_args()

    settings = get_settings()
    connector = ClinicalTrialsGovConnector(settings)
    page = connector.search_studies(
        RegistrySearchParams(
            condition=args.condition,
            country=args.country,
            page_size=max(1, min(args.limit, 10)),
            count_total=True,
        )
    )
    print(f"Fetched {len(page.studies)} studies (total_count={page.total_count})")
    for study in page.studies:
        nct_id = study.get("protocolSection", {}).get("identificationModule", {}).get("nctId")
        print(f"  - {nct_id}")
    return 0 if page.studies else 1


if __name__ == "__main__":
    sys.exit(main())
