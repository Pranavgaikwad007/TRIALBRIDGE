"""Phase 15: Tests for transactional email service, Redis rate limiter, and readiness."""

from __future__ import annotations

import logging
from unittest.mock import MagicMock

from app.core.config import Settings
from app.core.middleware import RedisRateLimiter
from app.services.email_service import EmailService
from fastapi.testclient import TestClient


def test_email_service_disabled_is_noop() -> None:
    svc = EmailService(Settings(app_env="test", email_provider="disabled"))
    result = svc.send_email_verification(to_email="user@example.org", token="raw-secret-token")
    assert result.delivered is False
    assert result.provider == "disabled"
    assert result.attempts == 0


def test_email_service_console_never_logs_raw_token(caplog) -> None:
    svc = EmailService(Settings(app_env="test", email_provider="console"))
    raw_token = "SUPER_SECRET_RAW_TOKEN_12345"
    with caplog.at_level(logging.INFO):
        result = svc.send_password_reset(to_email="user@example.org", token=raw_token)
    assert result.delivered is True
    assert result.provider == "console"
    assert raw_token not in caplog.text


def test_email_service_smtp_retries_and_succeeds(monkeypatch) -> None:
    svc = EmailService(
        Settings(
            app_env="test",
            email_provider="smtp",
            smtp_host="smtp.example.org",
            email_max_retries=2,
        )
    )
    calls = {"n": 0}

    def _flaky_send(**_kwargs):
        calls["n"] += 1
        if calls["n"] < 2:
            raise TimeoutError("transient")

    monkeypatch.setattr(svc, "_send_smtp", _flaky_send)
    result = svc.send_staff_invitation(
        to_email="coord@example.org",
        institution_name="Pilot Hospital",
        token="invite-token-abc",
    )
    assert result.delivered is True
    assert result.attempts == 2
    assert result.provider == "smtp"


def test_redis_rate_limiter_enforces_shared_limit_and_fail_policy() -> None:
    fake_redis = MagicMock()
    fake_redis.eval.side_effect = [(1, 60), (2, 59), (3, 58)]
    limiter = RedisRateLimiter(fake_redis, fail_open=False)

    assert limiter.allow("auth:ip:/login", limit=2, window_seconds=60) == (True, 0)
    assert limiter.allow("auth:ip:/login", limit=2, window_seconds=60) == (True, 0)
    allowed, retry = limiter.allow("auth:ip:/login", limit=2, window_seconds=60)
    assert allowed is False
    assert retry == 58

    # Redis outage with fail_open=False blocks safely.
    down_redis = MagicMock()
    down_redis.eval.side_effect = ConnectionError("down")
    closed = RedisRateLimiter(down_redis, fail_open=False)
    assert closed.allow("auth:ip:/login", limit=5, window_seconds=60)[0] is False

    # Redis outage with fail_open=True degrades open.
    opened = RedisRateLimiter(down_redis, fail_open=True)
    assert opened.allow("auth:ip:/login", limit=5, window_seconds=60) == (True, 0)


def test_health_ready_reports_vector_store_status(client: TestClient) -> None:
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    checks = resp.json()["checks"]
    assert checks["database"] == "ok"
    assert "vector_store" in checks
