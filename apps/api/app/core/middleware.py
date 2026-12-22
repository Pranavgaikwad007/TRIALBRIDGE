"""API security middleware: headers, request size limit, rate limiting, and CSRF."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import Settings

CSRF_COOKIE_NAME = "tb_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"
ACCESS_COOKIE_NAME = "tb_access"
REFRESH_COOKIE_NAME = "tb_refresh"

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_CSRF_EXEMPT_PATHS = frozenset(
    {
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/password-reset/request",
        "/api/v1/auth/password-reset/confirm",
        "/api/v1/auth/email/verify",
    }
)


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter (per process).

    For multi-worker production deployments, replace with a shared Redis-backed
    limiter behind an API gateway.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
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


rate_limiter = InMemoryRateLimiter()


class SecurityMiddleware(BaseHTTPMiddleware):
    """Applies baseline HTTP security headers, size limits, rate limits, and CSRF."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._settings = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # 1. Request body size limit (protect against payload-flooding DoS).
        content_length = request.headers.get("content-length")
        if content_length and content_length.isdigit():
            if int(content_length) > self._settings.max_request_body_bytes:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"detail": "Request body exceeds maximum allowed size."},
                )

        # 2. Rate limiting on authentication endpoints (brute-force protection).
        path = request.url.path
        if self._settings.rate_limit_enabled and path.startswith("/api/v1/auth/"):
            client_host = request.client.host if request.client else "unknown"
            key = f"auth:{client_host}:{path}"
            allowed, retry_after = rate_limiter.allow(
                key,
                limit=self._settings.auth_rate_limit_requests,
                window_seconds=self._settings.auth_rate_limit_window_seconds,
            )
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Too many authentication attempts. Please try again later."},
                    headers={"Retry-After": str(retry_after)},
                )

        # 3. CSRF double-submit verification for cookie-authenticated unsafe requests.
        if (
            request.method not in _SAFE_METHODS
            and path not in _CSRF_EXEMPT_PATHS
            and (request.cookies.get(ACCESS_COOKIE_NAME) or request.cookies.get(REFRESH_COOKIE_NAME))
            and not request.headers.get("authorization")
        ):
            csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
            csrf_header = request.headers.get(CSRF_HEADER_NAME)
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "CSRF verification failed."},
                )

        response = await call_next(request)

        # 4. Security response headers (defense in depth).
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
