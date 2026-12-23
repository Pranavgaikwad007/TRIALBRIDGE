# TrialBridge — Phase 18 Observability Architecture

## Components
- **Structured JSON Logging (`apps/api/app/core/logging.py`):** Single-line JSON logs with `timestamp`, `severity`, `service`, `environment`, `logger`, `message`, `request_id`, and `correlation_id`. Handler deduplication prevents duplicate lines.
- **Request Correlation (`apps/api/app/core/middleware.py`):** Propagates `X-Request-ID` and `X-Correlation-ID` headers via `contextvars` and echoes them on every response.
- **Error Tracking (`apps/api/app/core/error_tracking.py`):** Configurable `disabled` (default) or `sentry` via `ERROR_TRACKING_PROVIDER` + `SENTRY_DSN`. `scrub_event()` strips request bodies, cookies, and auth headers before export; gracefully degrades if unavailable.
- **Metrics (`apps/api/app/core/metrics.py`):** Bounded route-template HTTP request counts, duration sums, failure counters, and a 100-entry sanitized error ring buffer exported via admin-only `GET /api/v1/admin/operations/metrics` (Prometheus text format).
- **Worker Heartbeat (`apps/api/app/services/operations_service.py` + `app/worker.py`):** Periodic heartbeat written every 30s (`RUNNING` / `DELAYED` / `UNHEALTHY` / `MISSING`).
- **Admin Operations API (`apps/api/app/api/v1/admin_operations.py`):** Strictly guarded by `require_roles(UserRole.ADMIN)`.
- **Admin UI (`/app/admin`):** Displays real backend-derived platform health, Redis/vector status, worker heartbeat, and 5xx rate (never fabricated metrics).
