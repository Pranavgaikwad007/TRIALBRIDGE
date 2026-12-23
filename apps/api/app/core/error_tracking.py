"""Configurable, privacy-safe exception monitoring integration (Phase 18).

Supports ``disabled`` (default) and ``sentry`` (only when ``SENTRY_DSN`` is
explicitly configured and ``sentry-sdk`` is installed). Never sends patient
medical records, cookies, Authorization headers, or API keys to external tools.
"""

from __future__ import annotations

import logging
from typing import Any

from app.core.logging import redact_sensitive_text, request_id_var

logger = logging.getLogger(__name__)

_REDACTED_HEADERS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-admin-api-key",
        "x-patient-api-key",
        "x-csrf-token",
    }
)

_initialized = False


def scrub_event(event: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """Strip sensitive headers, request bodies, and credentials before export."""
    req = event.get("request")
    if isinstance(req, dict):
        # Never export request body (may contain patient medical facts or passwords).
        req.pop("data", None)
        req.pop("cookies", None)
        headers = req.get("headers")
        if isinstance(headers, dict):
            req["headers"] = {
                k: ("[REDACTED]" if k.lower() in _REDACTED_HEADERS else v)
                for k, v in headers.items()
            }

    message = event.get("message")
    if isinstance(message, str):
        event["message"] = redact_sensitive_text(message)

    tags = event.setdefault("tags", {})
    req_id = request_id_var.get()
    if req_id and isinstance(tags, dict):
        tags.setdefault("request_id", req_id)
    return event


def init_error_tracking(
    *,
    provider: str = "disabled",
    dsn: str | None = None,
    environment: str = "development",
    release: str | None = None,
    traces_sample_rate: float = 0.0,
) -> bool:
    """Initialize external error tracking safely; degrade cleanly if unavailable."""
    global _initialized
    if _initialized:
        return True
    if provider != "sentry" or not dsn:
        logger.info("Error tracking disabled (provider=%s).", provider)
        return False

    try:
        import sentry_sdk  # type: ignore[import-not-found]

        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            release=release,
            traces_sample_rate=max(0.0, min(traces_sample_rate, 1.0)),
            send_default_pii=False,
            before_send=scrub_event,
        )
        _initialized = True
        logger.info("Error tracking initialized (provider=sentry, environment=%s).", environment)
        return True
    except Exception as exc:
        logger.warning(
            "Error tracking unavailable; continuing without it (error=%s).",
            type(exc).__name__,
        )
        return False


def capture_exception(exc: Exception, *, context: dict[str, str] | None = None) -> None:
    """Forward an unexpected exception if monitoring is active."""
    if not _initialized:
        return
    try:
        import sentry_sdk  # type: ignore[import-not-found]

        with sentry_sdk.push_scope() as scope:
            if context:
                for key, value in context.items():
                    scope.set_tag(key, redact_sensitive_text(str(value))[:120])
            req_id = request_id_var.get()
            if req_id:
                scope.set_tag("request_id", req_id)
            sentry_sdk.capture_exception(exc)
    except Exception:
        # Monitoring must never crash application request handling.
        return
