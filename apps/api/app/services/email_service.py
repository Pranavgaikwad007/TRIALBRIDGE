"""Configurable transactional email service (Phase 15).

Guarantees:
- Never logs raw verification, password-reset, or invitation tokens.
- Supports ``disabled`` (safe default), ``console`` (metadata-only log), and ``smtp``
  (STARTTLS with bounded retries and timeouts).
- Credentials remain strictly server-side via environment configuration.
"""

from __future__ import annotations

import logging
import smtplib
import time
from dataclasses import dataclass
from email.message import EmailMessage
from urllib.parse import quote, urlsplit

from app.core.config import Settings

logger = logging.getLogger(__name__)


def _sanitize_header(value: str) -> str:
    """Strip CR/LF characters from header values to prevent header injection."""
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())


@dataclass(frozen=True)
class EmailDeliveryResult:
    delivered: bool
    provider: str
    template: str
    attempts: int
    error: str | None = None


class EmailService:
    """Sends transactional notifications without ever exposing raw secrets in logs."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _build_link(self, path: str, token: str) -> str:
        base = self._settings.frontend_base_url.rstrip("/")
        parsed = urlsplit(base)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("FRONTEND_BASE_URL must use an http or https URL.")
        return f"{base}{path}?token={quote(token, safe='')}"

    def _send_smtp(self, *, to_email: str, subject: str, body: str) -> None:
        host = self._settings.smtp_host
        if not host:
            raise RuntimeError("SMTP_HOST is not configured.")
        msg = EmailMessage()
        msg["Subject"] = _sanitize_header(subject)
        safe_from_name = _sanitize_header(self._settings.email_from_name)
        safe_from_addr = _sanitize_header(self._settings.email_from_address)
        msg["From"] = f"{safe_from_name} <{safe_from_addr}>"
        msg["To"] = _sanitize_header(to_email)
        msg.set_content(body)

        with smtplib.SMTP(
            host=host,
            port=self._settings.smtp_port,
            timeout=self._settings.smtp_timeout_seconds,
        ) as server:
            if self._settings.smtp_use_tls:
                server.starttls()
            if self._settings.smtp_username and self._settings.smtp_password:
                server.login(self._settings.smtp_username, self._settings.smtp_password)
            server.send_message(msg)

    def send(
        self,
        *,
        to_email: str,
        subject: str,
        body: str,
        template: str,
    ) -> EmailDeliveryResult:
        provider = self._settings.email_provider
        if provider == "disabled":
            return EmailDeliveryResult(
                delivered=False, provider="disabled", template=template, attempts=0
            )
        if provider == "console":
            # Never log message body or raw tokens.
            logger.info("Email [console] template=%s provider=console", template)
            return EmailDeliveryResult(
                delivered=True, provider="console", template=template, attempts=1
            )

        max_attempts = 1 + max(0, self._settings.email_max_retries)
        last_err: str | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                self._send_smtp(to_email=to_email, subject=subject, body=body)
                logger.info(
                    "Email delivered template=%s provider=smtp attempt=%d",
                    template,
                    attempt,
                )
                return EmailDeliveryResult(
                    delivered=True, provider="smtp", template=template, attempts=attempt
                )
            except Exception as exc:
                last_err = type(exc).__name__
                logger.warning(
                    "Email delivery failed template=%s attempt=%d/%d error=%s",
                    template,
                    attempt,
                    max_attempts,
                    last_err,
                )
                if attempt < max_attempts:
                    time.sleep(0.25 * attempt)

        return EmailDeliveryResult(
            delivered=False,
            provider="smtp",
            template=template,
            attempts=max_attempts,
            error=last_err,
        )

    def send_email_verification(self, *, to_email: str, token: str) -> EmailDeliveryResult:
        link = self._build_link("/login", token)
        return self.send(
            to_email=to_email,
            subject="Verify your TrialBridge email address",
            body=(
                "Welcome to TrialBridge.\n\n"
                f"Please verify your email using this single-use link:\n{link}\n\n"
                "If you did not create an account, you can ignore this message."
            ),
            template="email_verification",
        )

    def send_password_reset(self, *, to_email: str, token: str) -> EmailDeliveryResult:
        link = self._build_link("/reset-password", token)
        return self.send(
            to_email=to_email,
            subject="Reset your TrialBridge password",
            body=(
                "A password reset was requested for your TrialBridge account.\n\n"
                f"Use this single-use link to set a new password:\n{link}\n\n"
                "If you did not request this, you can safely ignore this message."
            ),
            template="password_reset",
        )

    def send_staff_invitation(
        self, *, to_email: str, institution_name: str, token: str
    ) -> EmailDeliveryResult:
        link = self._build_link("/app/institution", token)
        return self.send(
            to_email=to_email,
            subject=f"Invitation to join {institution_name} on TrialBridge",
            body=(
                f"You have been invited to join {institution_name} on TrialBridge.\n\n"
                f"Accept your single-use invitation link:\n{link}\n"
            ),
            template="staff_invitation",
        )
