# TrialBridge — Operations Guide

This document covers day-to-day operational tasks: logs, monitoring, common
procedures, and incident response.

---

## Health endpoints

| Endpoint | Purpose | Use for |
|----------|---------|---------|
| `GET /health` | Full check (API + database) | Manual verification |
| `GET /health/live` | Liveness probe | Docker HEALTHCHECK, Kubernetes liveness |
| `GET /health/ready` | Readiness probe | Load balancer, Kubernetes readiness |

All endpoints return JSON. None expose credentials or patient data.

```bash
# Quick production check:
curl -s https://your-domain/health/ready | jq .
```

---

## Viewing logs

```bash
# API logs (follow):
docker compose -f infrastructure/docker-compose.yml logs -f api

# Web logs (follow):
docker compose -f infrastructure/docker-compose.yml logs -f web

# PostgreSQL logs:
docker compose -f infrastructure/docker-compose.yml logs -f postgres

# Caddy access logs:
docker compose -f infrastructure/docker-compose.prod.yml logs -f proxy

# All services:
docker compose -f infrastructure/docker-compose.yml logs -f
```

### Log format

The API emits structured logs with the format:
```
2026-12-23T03:00:00+0000 | INFO | app.services.sync_service | Sync started: clinicaltrials_gov
```

Fields: `timestamp | level | logger | message`

Sensitive fields (API keys, passwords, tokens) are automatically redacted by
`SensitiveDataFilter` before logs are written.

### What NOT to log (enforced by `SensitiveDataFilter`)

The filter redacts any log message matching `api_key=...`, `password=...`,
`token=...`, `secret=...`, or `authorization=...`. Do not add logging
statements that include full patient profiles or medical record contents.

---

## Monitoring

### Application-level metrics to track

| Metric | Endpoint or log field | Threshold (example) |
|--------|----------------------|---------------------|
| API error rate | HTTP 5xx responses | Alert if > 1% over 5 min |
| Request latency (p99) | Access log / APM | Alert if > 2 s |
| Database health | `/health/ready` checks.database | Alert if `error` |
| Sync run failures | Log: `Sync failed` | Alert on any failure |
| Index rebuild errors | Log: `reindex error` | Alert on any error |
| Container restarts | `docker stats` / Docker events | Alert if restart count > 3 |

### Recommended monitoring stack (not included, requires setup)

- **Uptime:** UptimeRobot or BetterUptime — monitor `/health/live` from outside.
- **Error tracking:** Sentry — set `SENTRY_DSN` in the API environment.
- **Logs and metrics:** Grafana + Loki (self-hosted) or Datadog.
- **APM:** OpenTelemetry (set `OTEL_EXPORTER_OTLP_ENDPOINT`).

None of these are required to run TrialBridge, but they significantly improve
incident detection time.

---

## Common operational procedures

### Force a registry synchronisation

```bash
# Trigger an immediate sync of ClinicalTrials.gov via the admin API.
curl -X POST http://localhost:8000/api/v1/admin/sync/clinicaltrials_gov \
     -H "X-Admin-API-Key: ${ADMIN_API_KEY}"
```

### Rebuild the semantic index

```bash
docker compose exec api python scripts/reindex_semantic.py
```

This re-embeds all trials in PostgreSQL. Existing search results are served
from the old index until the rebuild completes.

### Run database migrations manually

```bash
docker compose exec api alembic upgrade head
```

### Check migration state

```bash
docker compose exec api alembic current
docker compose exec api alembic history --verbose
```

### Rotate a secret key

1. Generate a new key:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Update `.env` on the server.
3. Restart the API container:
   ```bash
   docker compose restart api
   ```
4. For `AUTH_JWT_SECRET`: existing JWT sessions will be invalidated.
   Users will need to log in again.
5. For `FIELD_ENCRYPTION_KEY`: re-encryption of stored fields is required.
   Contact the development team before rotating this key.

### Scale API workers

```bash
# Edit .env:
UVICORN_WORKERS=4

# Restart the API container:
docker compose restart api
```

Note: the in-memory rate limiter and BM25 index are per-process. With multiple
workers, rate limiting is per-worker, not global. For true per-IP global rate
limiting across workers, place a rate-limiting reverse proxy in front.

---

## Deployment rollback

```bash
# On the deployment server:
export APP_VERSION=<previous-version>
docker compose \
  -f infrastructure/docker-compose.yml \
  -f infrastructure/docker-compose.prod.yml \
  up -d

# Verify health:
curl https://your-domain/health/ready
```

If the rollback involves a schema change, restore from backup rather than
running `alembic downgrade`.

---

## Incident response (basics)

### API returning 500 errors

1. Check logs: `docker compose logs api | tail -100`
2. Check database: `curl https://your-domain/health/ready`
3. If database is `error`, check PostgreSQL container health:
   ```bash
   docker compose ps postgres
   docker compose logs postgres | tail -50
   ```
4. If the container is healthy but the API is not responding, restart it:
   ```bash
   docker compose restart api
   ```
5. If the problem persists after restart, roll back to the previous version.

### Database unreachable

1. Check the PostgreSQL container is running: `docker compose ps postgres`
2. Check disk space on the host: `df -h`
3. Check container logs: `docker compose logs postgres`
4. If data may be corrupt, stop writes (stop the API), take a backup of the
   current state for forensic purposes, then restore from the last clean backup.

### Sync failures

Sync failures are logged at `ERROR` level. A failed sync does NOT modify
existing trial records — the sync service uses a create-or-update strategy
that leaves existing data intact on failure.

1. Check the log: `docker compose logs api | grep "Sync failed"`
2. Check registry availability (ClinicalTrials.gov status page).
3. If the registry is available, trigger a manual sync:
   ```bash
   curl -X POST http://localhost:8000/api/v1/admin/sync/clinicaltrials_gov \
        -H "X-Admin-API-Key: ${ADMIN_API_KEY}"
   ```
4. If sync continues to fail, check `SYNC_ALERT_WEBHOOK_URL` for automated alerts.

---

## Scheduled maintenance

| Task | Frequency | Method |
|------|-----------|--------|
| PostgreSQL backup | Daily 03:30 UTC | Cron (see BACKUP_AND_RECOVERY.md) |
| Registry sync | Daily 03:00 UTC | APScheduler (in-process) |
| Dependency vulnerability scan | Per pull request | `pip-audit` / `npm audit` in CI |
| Restore test | Quarterly | Manual (staging environment) |
| Secret rotation | Annually or on compromise | Manual |
