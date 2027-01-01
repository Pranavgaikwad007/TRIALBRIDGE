"""API security middleware: headers, request size limit, rate limiting, and CSRF."""

from __future__ import annotations

import hmac
import logging
import re
import threading
import time
from collections import defaultdict, deque
from typing import Any
from uuid import uuid4

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import Settings
from app.core.logging import correlation_id_var, request_id_var
from app.core.metrics import metrics

logger = logging.getLogger(__name__)

CSRF_COOKIE_NAME = "tb_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"
ACCESS_COOKIE_NAME = "tb_access"
REFRESH_COOKIE_NAME = "tb_refresh"

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_SAFE_TRACE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _safe_trace_id(raw_value: str | None, fallback: str) -> str:
    """Validate inbound request/correlation IDs to prevent header and log injection."""
    if raw_value and _SAFE_TRACE_ID_RE.fullmatch(raw_value.strip()):
        return raw_value.strip()
    return fallback
_CSRF_EXEMPT_PATHS = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/password-reset/request",
        "/api/v1/auth/password-reset/confirm",
        "/api/v1/auth/email/verify",
    }
)

# Atomic fixed-window counter script for Redis (shared across API workers).
_REDIS_RATE_LIMIT_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('TTL', KEYS[1])
return {current, ttl}
"""


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter (per process, dev/single-worker)."""

    def __init__(self, *, max_keys: int = 10_000) -> None:
        self._lock = threading.Lock()
        self._max_keys = max(100, max_keys)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, cutoff: float) -> None:
        stale_keys = [k for k, v in self._buckets.items() if not v or v[-1] <= cutoff]
        for k in stale_keys:
            self._buckets.pop(k, None)
        if len(self._buckets) >= self._max_keys:
            # Evict the oldest bucket(s) so memory stays strictly bounded.
            oldest = sorted(
                self._buckets.items(), key=lambda item: item[1][-1] if item[1] else 0.0
            )
            excess = len(self._buckets) - self._max_keys + 1
            for k, _ in oldest[:excess]:
                self._buckets.pop(k, None)

    def allow(self, key: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if key not in self._buckets and len(self._buckets) >= self._max_keys:
                self._prune(cutoff)
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class RedisRateLimiter:
    """Atomic Redis-backed rate limiter shared across multiple API workers."""

    def __init__(self, redis_client: Any, *, fail_open: bool = False) -> None:
        self._client = redis_client
        self._fail_open = fail_open

    def allow(self, key: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        namespaced = f"tb:rl:{key}"
        try:
            count, ttl = self._client.eval(_REDIS_RATE_LIMIT_LUA, 1, namespaced, window_seconds)
            retry_after = max(1, int(ttl if ttl and ttl > 0 else window_seconds))
            if int(count) > limit:
                return False, retry_after
            return True, 0
        except Exception as exc:
            logger.error("Redis rate limiter unavailable error=%s", type(exc).__name__)
            if self._fail_open:
                return True, 0
            return False, max(1, min(window_seconds, 10))


def build_rate_limiter(settings: Settings) -> InMemoryRateLimiter | RedisRateLimiter:
    """Build the configured rate limiter backend."""
    if settings.rate_limit_backend == "redis" and settings.redis_url:
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(
                settings.redis_url,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
            return RedisRateLimiter(client, fail_open=settings.rate_limit_fail_open)
        except Exception as exc:
            logger.error("Failed to initialize Redis rate limiter error=%s", type(exc).__name__)
            if not settings.rate_limit_fail_open:
                return RedisRateLimiter(_UnavailableRedisClient(), fail_open=False)
    return rate_limiter


class _UnavailableRedisClient:
    def eval(self, *_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("Redis client unavailable")


rate_limiter = InMemoryRateLimiter()


class SecurityMiddleware(BaseHTTPMiddleware):
    """Applies baseline HTTP security headers, size limits, rate limits, and CSRF."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._settings = settings
        self._limiter = build_rate_limiter(settings)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        req_id = _safe_trace_id(request.headers.get("x-request-id"), uuid4().hex)
        corr_id = _safe_trace_id(request.headers.get("x-correlation-id"), req_id)
        req_token = request_id_var.set(req_id)
        corr_token = correlation_id_var.set(corr_id)
        started = time.perf_counter()

        try:
            # 1. Request body size limit (protect against payload-flooding DoS).
            content_length = request.headers.get("content-length")
            if content_length and content_length.isdigit():
                if int(content_length) > self._settings.max_request_body_bytes:
                    response: Response = JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={"detail": "Request body exceeds maximum allowed size."},
                    )
                    return self._finalize_response(response, request, req_id, corr_id, started)

            # 2. Rate limiting on authentication endpoints (brute-force protection).
            path = request.url.path
            if self._settings.rate_limit_enabled and path.startswith("/api/v1/auth/"):
                client_host = request.client.host if request.client else "unknown"
                key = f"auth:{client_host}:{path}"
                allowed, retry_after = self._limiter.allow(
                    key,
                    limit=self._settings.auth_rate_limit_requests,
                    window_seconds=self._settings.auth_rate_limit_window_seconds,
                )
                if not allowed:
                    response = JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content={
                            "detail": "Too many authentication attempts. Please try again later."
                        },
                        headers={"Retry-After": str(retry_after)},
                    )
                    return self._finalize_response(response, request, req_id, corr_id, started)

            # 3. CSRF double-submit verification for cookie-authenticated unsafe requests.
            auth_header = request.headers.get("authorization", "")
            scheme, _, bearer_token = auth_header.partition(" ")
            has_bearer_auth = scheme.lower() == "bearer" and bool(bearer_token.strip())
            if (
                request.method not in _SAFE_METHODS
                and path not in _CSRF_EXEMPT_PATHS
                and (
                    request.cookies.get(ACCESS_COOKIE_NAME)
                    or request.cookies.get(REFRESH_COOKIE_NAME)
                )
                and not has_bearer_auth
            ):
                csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
                csrf_header = request.headers.get(CSRF_HEADER_NAME)
                if (
                    not csrf_cookie
                    or not csrf_header
                    or not hmac.compare_digest(csrf_cookie, csrf_header)
                ):
                    response = JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "CSRF verification failed."},
                    )
                    return self._finalize_response(response, request, req_id, corr_id, started)

            response = await call_next(request)
            return self._finalize_response(response, request, req_id, corr_id, started)
        finally:
            request_id_var.reset(req_token)
            correlation_id_var.reset(corr_token)

    def _finalize_response(
        self,
        response: Response,
        request: Request,
        req_id: str,
        corr_id: str,
        started: float,
    ) -> Response:
        duration_ms = (time.perf_counter() - started) * 1000.0
        route_obj = request.scope.get("route")
        route_template = getattr(route_obj, "path", None) or "<unmatched>"
        metrics.record_http_request(
            method=request.method,
            route=route_template,
            status_code=response.status_code,
            duration_ms=duration_ms,
            request_id=req_id,
        )
        # 4. Security & correlation response headers (defense in depth).
        response.headers.setdefault("X-Request-ID", req_id)
        response.headers.setdefault("X-Correlation-ID", corr_id)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=(self)"
        )
        response.headers.setdefault("Cache-Control", "no-store")
        if self._settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response
