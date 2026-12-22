"""Security helpers for administrative API endpoints."""

from __future__ import annotations

import hmac
import logging

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

admin_api_key_header = APIKeyHeader(name="X-Admin-API-Key", auto_error=False)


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
    configured_key = settings.admin_api_key
    if configured_key:
        if not api_key or not hmac.compare_digest(api_key, configured_key):
            logger.warning("Rejected unauthorized admin endpoint access attempt")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing X-Admin-API-Key header.",
            )
        return

    if settings.app_env == "development" and settings.admin_allow_dev_open:
        logger.warning(
            "Admin endpoint accessed without API key because ADMIN_ALLOW_DEV_OPEN=true "
            "in development mode."
        )
        return

    logger.error(
        "Admin endpoint blocked: ADMIN_API_KEY is not configured for APP_ENV=%s",
        settings.app_env,
    )
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            "Administrative synchronization endpoint is disabled until ADMIN_API_KEY "
            "is configured (or ADMIN_ALLOW_DEV_OPEN=true in development)."
        ),
    )
