# TrialBridge — Operations Runbook (Phase 18)

## Quick Checks
1. Process liveness: `GET /health/live`
2. Dependency readiness: `GET /health/ready` (checks `database`, `redis` when enabled, `vector_store` when ChromaDB configured)
3. Admin overview: `GET /api/v1/admin/operations/overview` (ADMIN role required)
4. Registry sync health: `GET /api/v1/admin/operations/registry-health`
5. Worker heartbeat: `GET /api/v1/admin/operations/worker-health`
6. Recent sanitized errors: `GET /api/v1/admin/operations/recent-errors`

## Common Recovery Actions
- **Redis down (`checks.redis == "error"`):** Auth endpoints fail closed safely. Restart `trialbridge-redis` in Render and verify `/health/ready` returns `200`.
- **Worker heartbeat `DELAYED` or `UNHEALTHY`:** Inspect `trialbridge-sync-worker` logs and restart the worker service. Confirm `trialbridge-api` still has `SYNC_SCHEDULER_ENABLED=false`.
- **Registry sync `FAILED` / `STALE`:** Inspect `GET /api/v1/admin/sync/errors`; trigger manual sync via `POST /api/v1/admin/sync/run` after resolving upstream connectivity.
- **Vector index lost:** Rebuild from PostgreSQL via `POST /api/v1/admin/semantic/reindex` or `scripts/reindex_semantic.py`.
