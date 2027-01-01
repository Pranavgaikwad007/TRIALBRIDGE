"""Bounded, privacy-safe operational metrics and recent-error ring buffer (Phase 18).

Guarantees:
- Never uses raw query strings, patient IDs, or medical text as metric labels.
- Uses bounded route templates and status classes to avoid cardinality blowups.
- Supports Prometheus text exposition format on an admin-protected endpoint.
"""

from __future__ import annotations

import threading
from collections import Counter, deque
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True)
class OperationalErrorEntry:
    timestamp: str
    error_category: str
    route: str
    status_code: int
    request_id: str | None


def _escape_prometheus_label(value: str) -> str:
    """Escape a Prometheus label value per the text exposition format."""
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "")
        .replace('"', '\\"')
    )


class OperationalMetrics:
    """Thread-safe in-process metrics collector."""

    def __init__(self, *, max_recent_errors: int = 100) -> None:
        self._lock = threading.Lock()
        self._http_requests: Counter[tuple[str, str, str]] = Counter()
        self._http_duration_sum_ms: dict[tuple[str, str], float] = {}
        self._http_duration_count: Counter[tuple[str, str]] = Counter()
        self._counters: Counter[str] = Counter()
        self._recent_errors: deque[OperationalErrorEntry] = deque(maxlen=max_recent_errors)

    def reset(self) -> None:
        with self._lock:
            self._http_requests.clear()
            self._http_duration_sum_ms.clear()
            self._http_duration_count.clear()
            self._counters.clear()
            self._recent_errors.clear()

    def record_http_request(
        self,
        *,
        method: str,
        route: str,
        status_code: int,
        duration_ms: float,
        request_id: str | None = None,
    ) -> None:
        status_class = f"{status_code // 100}xx"
        safe_route = route[:120] if route else "/unknown"
        with self._lock:
            self._http_requests[(method, safe_route, status_class)] += 1
            dur_key = (method, safe_route)
            self._http_duration_sum_ms[dur_key] = (
                self._http_duration_sum_ms.get(dur_key, 0.0) + max(0.0, duration_ms)
            )
            self._http_duration_count[dur_key] += 1
            if status_code >= 500:
                self._counters["http_5xx_total"] += 1
                self._recent_errors.appendleft(
                    OperationalErrorEntry(
                        timestamp=datetime.now(UTC).isoformat(),
                        error_category="http_5xx",
                        route=safe_route,
                        status_code=status_code,
                        request_id=request_id,
                    )
                )

    def increment(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] += amount

    def record_error(
        self,
        *,
        category: str,
        route: str,
        status_code: int = 500,
        request_id: str | None = None,
    ) -> None:
        with self._lock:
            self._counters[f"error_{category}_total"] += 1
            self._recent_errors.appendleft(
                OperationalErrorEntry(
                    timestamp=datetime.now(UTC).isoformat(),
                    error_category=category[:60],
                    route=route[:120],
                    status_code=status_code,
                    request_id=request_id,
                )
            )

    def recent_errors(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(entry) for entry in list(self._recent_errors)[: max(1, limit)]]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total_requests = sum(self._http_requests.values())
            total_5xx = self._counters.get("http_5xx_total", 0)
            error_rate = round(total_5xx / total_requests, 4) if total_requests > 0 else 0.0
            return {
                "total_requests": total_requests,
                "http_5xx_total": total_5xx,
                "error_rate": error_rate,
                "counters": dict(self._counters),
            }

    def render_prometheus(self) -> str:
        lines: list[str] = [
            "# HELP trialbridge_http_requests_total HTTP requests by method, route, status class.",
            "# TYPE trialbridge_http_requests_total counter",
        ]
        with self._lock:
            for (method, route, status_class), count in sorted(self._http_requests.items()):
                esc_method = _escape_prometheus_label(method)
                esc_route = _escape_prometheus_label(route)
                esc_status = _escape_prometheus_label(status_class)
                lines.append(
                    f'trialbridge_http_requests_total{{method="{esc_method}",'
                    f'route="{esc_route}",status="{esc_status}"}} {count}'
                )
            lines.append("# HELP trialbridge_http_request_duration_ms_sum Total HTTP latency ms.")
            lines.append("# TYPE trialbridge_http_request_duration_ms_sum counter")
            for (method, route), total_ms in sorted(self._http_duration_sum_ms.items()):
                esc_method = _escape_prometheus_label(method)
                esc_route = _escape_prometheus_label(route)
                lines.append(
                    f'trialbridge_http_request_duration_ms_sum{{method="{esc_method}",'
                    f'route="{esc_route}"}} {total_ms:.2f}'
                )
            for name, count in sorted(self._counters.items()):
                safe_name = name.replace("-", "_")
                lines.append(f"trialbridge_{safe_name} {count}")
        return "\n".join(lines) + "\n"


metrics = OperationalMetrics()
