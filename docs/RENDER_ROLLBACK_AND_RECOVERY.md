# TrialBridge — Render Rollback and Recovery

## 1. Application Rollback
1. Open the affected service (`trialbridge-api`, `trialbridge-web`, or `trialbridge-sync-worker`) in the Render Dashboard.
2. Select **Events**, locate the last known-healthy deploy, and click **Rollback to this deploy**.
3. Verify `GET /health/live` and `GET /health/ready` return HTTP `200`.

## 2. Database Rollback
- Prefer **forward-fix** migrations over destructive downgrades.
- Only run `alembic downgrade <revision>` if the migration was explicitly verified reversible on an isolated copy (e.g. `0007_research_network` → `0006_auth_privacy_security` verified in Phase 16).
- For severe data corruption, restore from Render PITR / latest verified backup into a new database instance and repoint `DATABASE_URL` after validation.

## 3. Redis / Rate Limiter Outage
- `trialbridge-api` runs with `RATE_LIMIT_BACKEND=redis` and `RATE_LIMIT_FAIL_OPEN=false`.
- If `trialbridge-redis` restarts or becomes unreachable, `/health/ready` returns `503` (`checks.redis = "error"`) and auth endpoints fail closed safely until Redis recovers.

## 4. Vector Index Recovery
- Because PostgreSQL is the authoritative source of trial records, any lost or corrupted ChromaDB/in-memory vector index is fully rebuilt via `POST /api/v1/admin/semantic/reindex` or `scripts/reindex_semantic.py`.
