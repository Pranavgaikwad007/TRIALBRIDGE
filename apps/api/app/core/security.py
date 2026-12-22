"""Security helpers for administrative and patient-data API endpoints."""

from __future__ import annotations

import hmac
import logging

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

admin_api_key_header = APIKeyHeader(name="X-Admin-API-Key", auto_error=False)
patient_api_key_header = APIKeyHeader(name="X-Patient-API-Key", auto_error=False)


def _enforce_api_key(
    *,
    configured_key: str | None,
    provided_key: str | None,
    settings: Settings,
    dev_open: bool,
    header_name: str,
    scope: str,
) -> None:
    """Shared fail-closed API-key enforcement used by admin and patient scopes."""
    if configured_key:
        if not provided_key or not hmac.compare_digest(provided_key, configured_key):
            logger.warning("Rejected unauthorized %s endpoint access attempt", scope)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid or missing {header_name} header.",
            )
        return

    if settings.app_env == "development" and dev_open:
        logger.warning(
            "%s endpoint accessed without an API key because dev-open is enabled in "
            "development mode.",
            scope,
        )
        return

    logger.error(
        "%s endpoint blocked: no API key configured for APP_ENV=%s",
        scope,
        settings.app_env,
    )
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            f"The {scope} endpoint is disabled until its API key is configured (or "
            "dev-open is enabled in development)."
        ),
    )


def require_admin_access(
    api_key: str | None = Security(admin_api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce authentication on administrative synchronization endpoints.

    Rules:
    - If `ADMIN_API_KEY` is configured, callers MUST supply a matching
      `X-Admin-API-Key` header (compared in constant time).
    - If `ADMIN_API_KEY` is unset:
      - Only allowed when `APP_ENV=development` AND `ADMIN_ALLOW_DEV_OPEN=true`.
      - Otherwise fails closed with HTTP 503.
    """
    _enforce_api_key(
        configured_key=settings.admin_api_key,
        provided_key=api_key,
        settings=settings,
        dev_open=settings.admin_allow_dev_open,
        header_name="X-Admin-API-Key",
        scope="administrative",
    )


def require_patient_access(
    api_key: str | None = Security(patient_api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce authentication on patient-related endpoints.

    Patient data is protected by a **separate** key from the administrative key
    so access can be scoped independently (least privilege).

    Rules:
    - If `PATIENT_DATA_API_KEY` is configured, callers MUST supply a matching
      `X-Patient-API-Key` header (compared in constant time).
    - If unset, access is allowed ONLY when `APP_ENV=development` AND
      `PATIENT_ALLOW_DEV_OPEN=true`; otherwise it fails closed with HTTP 503.

    Limitation: this guards *who* can reach the endpoints; TrialBridge does not
    yet implement per-user identity or per-profile authorization, so these
    endpoints are NOT production-ready. See the privacy documentation.
    """
    _enforce_api_key(
        configured_key=settings.patient_data_api_key,
        provided_key=api_key,
        settings=settings,
        dev_open=settings.patient_allow_dev_open,
        header_name="X-Patient-API-Key",
        scope="patient-data",
    )
