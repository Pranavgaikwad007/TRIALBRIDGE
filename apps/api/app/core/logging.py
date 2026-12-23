"""Structured JSON logging configuration with request/correlation IDs and redaction."""

from __future__ import annotations

import contextvars
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)
correlation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "correlation_id", default=None
)

REDACTED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(bearer)\s+([A-Za-z0-9\-._~+/]+=*)"),
    re.compile(
        r"(?i)(api[_-]?key|authorization|cookie|set-cookie|password|passwd|"
        r"smtp[_-]?password|secret|token|dsn)\s*[:=]\s*([^\s,;]+)"
    ),
)


def redact_sensitive_text(text: str) -> str:
    """Mask accidental secrets, tokens, cookies, or credentials in text."""
    sanitized = text
    for pattern in REDACTED_PATTERNS:
        sanitized = pattern.sub(r"\1=[REDACTED]", sanitized)
    return sanitized


class SensitiveDataFilter(logging.Filter):
    """Mask accidental secrets or credentials in log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        sanitized = redact_sensitive_text(message)
        if sanitized != message:
            record.msg = sanitized
            record.args = ()
        return True


class JsonLogFormatter(logging.Formatter):
    """Emit structured, single-line JSON log records safe for log aggregators."""

    def __init__(self, *, service: str = "trialbridge-api", environment: str = "development"):
        super().__init__()
        self._service = service
        self._environment = environment

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "severity": record.levelname,
            "service": self._service,
            "environment": self._environment,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
            "request_id": request_id_var.get(),
            "correlation_id": correlation_id_var.get(),
        }
        for field in ("operation", "duration_ms", "outcome", "error_category"):
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = val
        return json.dumps(payload, default=str)


def configure_logging(
    level: str = "INFO",
    *,
    service: str = "trialbridge-api",
    environment: str = "development",
    json_format: bool = True,
) -> None:
    """Configure root logging once (no duplicate handlers) with redaction."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler()
    if json_format:
        handler.setFormatter(JsonLogFormatter(service=service, environment=environment))
    else:
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
    handler.addFilter(SensitiveDataFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
