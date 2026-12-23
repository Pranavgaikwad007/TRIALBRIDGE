"""Phase 16: Multi-worker Redis rate limiting, concurrency, and expiry validation tests."""

from __future__ import annotations

import threading
import time

from app.core.config import Settings
from app.core.middleware import InMemoryRateLimiter, RedisRateLimiter, build_rate_limiter


class _AtomicFakeRedis:
    """Thread-safe in-process simulator of the Redis Lua INCR+EXPIRE script."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts: dict[str, int] = {}
        self._expires_at: dict[str, float] = {}
        self.down = False
        self.timeout = False

    def eval(self, _script: str, _numkeys: int, key: str, window_seconds: int) -> list[int]:
        if self.timeout:
            raise TimeoutError("Redis command timed out")
        if self.down:
            raise ConnectionError("Redis unavailable")
        now = time.monotonic()
        with self._lock:
            exp = self._expires_at.get(key)
            if exp is None or now >= exp:
                self._counts[key] = 0
                self._expires_at[key] = now + window_seconds
            self._counts[key] += 1
            ttl = max(1, int(self._expires_at[key] - now))
            return [self._counts[key], ttl]


def test_redis_limiter_shared_across_multiple_workers_concurrently() -> None:
    shared_redis = _AtomicFakeRedis()
    worker_a = RedisRateLimiter(shared_redis, fail_open=False)
    worker_b = RedisRateLimiter(shared_redis, fail_open=False)

    allowed_flags: list[bool] = []
    lock = threading.Lock()

    def _hit(limiter: RedisRateLimiter) -> None:
        ok, _ = limiter.allow("auth:10.0.0.1:/api/v1/auth/login", limit=5, window_seconds=60)
        with lock:
            allowed_flags.append(ok)

    threads = [
        threading.Thread(target=_hit, args=(worker_a if i % 2 == 0 else worker_b,))
        for i in range(12)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sum(allowed_flags) == 5
    assert allowed_flags.count(False) == 7


def test_redis_limiter_fixed_window_expiry_and_restart_recovery() -> None:
    shared_redis = _AtomicFakeRedis()
    limiter = RedisRateLimiter(shared_redis, fail_open=False)

    assert limiter.allow("auth:k", limit=1, window_seconds=1)[0] is True
    assert limiter.allow("auth:k", limit=1, window_seconds=1)[0] is False

    # Simulate timeout (fail-closed).
    shared_redis.timeout = True
    assert limiter.allow("auth:k", limit=1, window_seconds=1)[0] is False
    shared_redis.timeout = False

    # Simulate restart / window expiry.
    time.sleep(1.05)
    assert limiter.allow("auth:k", limit=1, window_seconds=1)[0] is True


def test_memory_backend_fallback_and_factory() -> None:
    settings = Settings(app_env="test", rate_limit_backend="memory")
    limiter = build_rate_limiter(settings)
    assert isinstance(limiter, InMemoryRateLimiter)
    limiter.reset()
    assert limiter.allow("auth:m", limit=2, window_seconds=60)[0] is True
    assert limiter.allow("auth:m", limit=2, window_seconds=60)[0] is True
    assert limiter.allow("auth:m", limit=2, window_seconds=60)[0] is False
