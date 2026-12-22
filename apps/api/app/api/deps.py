"""Reusable FastAPI dependency providers."""

from __future__ import annotations

from collections.abc import Generator

from app.core.config import Settings, get_settings
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from fastapi import Depends


def get_clinicaltrials_connector(
    settings: Settings = Depends(get_settings),
) -> Generator[ClinicalTrialsGovConnector, None, None]:
    """Provide a scoped ClinicalTrials.gov API v2 connector."""
    connector = ClinicalTrialsGovConnector(
        base_url=settings.clinicaltrials_api_base_url,
        timeout_seconds=settings.clinicaltrials_timeout_seconds,
        max_retries=settings.clinicaltrials_max_retries,
        retry_backoff_seconds=settings.clinicaltrials_retry_backoff_seconds,
        user_agent=settings.clinicaltrials_user_agent,
    )
    try:
        yield connector
    finally:
        connector.close()
