# TrialBridge — Pilot Operations Guide (Phase 14)

## 1. Pre-Launch Checklist
- Configure strong secrets in environment/secrets manager:
  - `AUTH_JWT_SECRET` (>= 32 random chars)
  - `ADMIN_API_KEY` and `PATIENT_DATA_API_KEY` (distinct values)
  - `FIELD_ENCRYPTION_KEY` (Fernet key)
  - `POSTGRES_PASSWORD` (do **not** use `trialbridge_dev_password`)
- Set `APP_ENV=production`, `DEBUG=false`, `ADMIN_ALLOW_DEV_OPEN=false`, `PATIENT_ALLOW_DEV_OPEN=false`, `AUTH_EXPOSE_DEV_TOKENS=false`.
- Set explicit `CORS_ORIGINS` (never `*`).
- Verify `infrastructure/Caddyfile` domain (`TRIALBRIDGE_DOMAIN`) and HTTPS redirect.
- Run `alembic upgrade head` against PostgreSQL before routing traffic.
- Confirm `/health/live` and `/health/ready` return HTTP `200`.

## 2. Routine Monitoring
- **API & DB health:** Poll `/health/ready`.
- **Registry sync:** `GET /api/v1/registries/status` and `GET /api/v1/admin/sync/status`, `/history`, `/errors`.
- **Search / Index health:** `GET /api/v1/admin/hybrid/status` and `GET /api/v1/admin/semantic/status`.
- **AI evaluation QA:** `GET /api/v1/evaluation/latest` and `/app/evaluation`.
- **Audit trail:** `GET /api/v1/auth/admin/audit-events`.

## 3. Institution Verification & Suspension
- Review pending registrations: `GET /api/v1/admin/institutions?verification_status=PENDING_VERIFICATION`.
- Verify only after completing `docs/INSTITUTION_VERIFICATION_SOP.md`: `POST /api/v1/admin/institutions/{id}/verify`.
- Immediately suspend on compliance concern: `POST /api/v1/admin/institutions/{id}/suspend` (blocks all enquiry inbox, detail, message, history, status, and response access).

## 4. Backup, Restore & Rollback
- Backup: `scripts/backup_postgres.sh` (see `docs/BACKUP_AND_RECOVERY.md`).
- Restore: `scripts/restore_postgres.sh` (verify regularly on a non-production database).
- Rollback: redeploy the previous pinned `APP_VERSION` image tag in `infrastructure/docker-compose.prod.yml` and review Alembic migration compatibility (`alembic downgrade` only if explicitly verified).
