# TrialBridge — Phase 15 Deployment Report

**Date:** 2026-12-23

## 1. Deployment Configuration Ready
- `infrastructure/docker-compose.prod.yml` now defines:
  - `postgres` (internal network, no public port)
  - `redis` (`redis:7.4-alpine`, internal backend network, healthcheck)
  - `api` (`RATE_LIMIT_BACKEND=redis`, `SYNC_SCHEDULER_ENABLED=false`, depends on healthy `postgres` & `redis`)
  - `sync-worker` (dedicated single-process scheduler running `python -m app.worker` with `SYNC_SCHEDULER_ENABLED=true`)
  - `web` (Next.js standalone production image)
  - `proxy` (Caddy TLS termination & HTTP→HTTPS redirect)
- `GET /health/ready` reports both `database` and `vector_store` status.
- `scripts/smoke_test_clinicaltrials.py` provides a read-only ClinicalTrials.gov API v2 smoke test.

## 2. Verification Status on This Host
- **Docker CLI:** `29.6.1` installed.
- **Docker daemon:** **NOT running** (`npipe:////./pipe/dockerDesktopLinuxEngine` unavailable), so image builds and compose startup were **not** executed in this session.
- **Staging environment:** **NOT deployed** — no staging domain, cloud host, or TLS credentials configured. No URLs are claimed.
- **Backup / restore / rollback:** Scripts exist (`scripts/backup_postgres.sh`, `scripts/restore_postgres.sh`); live execution on staging PostgreSQL remains pending.
