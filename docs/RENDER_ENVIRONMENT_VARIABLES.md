# TrialBridge — Render Environment Variables

All names match `apps/api/app/core/config.py` and `apps/web/src/lib/api/config.ts` exactly. Never commit secret values to Git.

## `trialbridge-api` & `trialbridge-sync-worker`

| Variable | Source | Value / Notes |
|---|---|---|
| `PYTHON_VERSION` | Blueprint | `3.12.9` |
| `APP_ENV` | Blueprint | `production` |
| `DEBUG` | Blueprint | `false` |
| `LOG_LEVEL` | Blueprint | `INFO` |
| `DATABASE_URL` | `fromDatabase` (`trialbridge-db`) | Render `postgres://` / `postgresql://` URLs are auto-normalized to `postgresql+psycopg://` by `Settings.normalize_database_url`. |
| `REDIS_URL` | `fromService` (`trialbridge-redis`) | Private internal connection string (API only). |
| `RATE_LIMIT_ENABLED` | Blueprint | `true` |
| `RATE_LIMIT_BACKEND` | Blueprint | `redis` (fail-closed) |
| `RATE_LIMIT_FAIL_OPEN` | Blueprint | `false` |
| `SYNC_SCHEDULER_ENABLED` | Blueprint | `false` on `trialbridge-api`; `true` on `trialbridge-sync-worker` |
| `ADMIN_ALLOW_DEV_OPEN` | Blueprint | `false` |
| `PATIENT_ALLOW_DEV_OPEN` | Blueprint | `false` |
| `AUTH_EXPOSE_DEV_TOKENS` | Blueprint | `false` |
| `AUTH_COOKIE_SECURE` | Blueprint | `true` |
| `AUTH_COOKIE_SAMESITE` | Blueprint | `lax` (set `none` only if required for cross-site HTTPS cookies) |
| `AUTH_JWT_SECRET` | Manual secret (`sync: false`) | Random string, **>= 32 characters** (enforced at startup). |
| `ADMIN_API_KEY` | Manual secret (`sync: false`) | Distinct random key for admin endpoints. |
| `PATIENT_DATA_API_KEY` | Manual secret (`sync: false`) | Distinct random key for patient-data service endpoints. |
| `FIELD_ENCRYPTION_KEY` | Manual secret (`sync: false`) | Optional Fernet key for sensitive field encryption. |
| `CORS_ORIGINS` | Manual (`sync: false`) | Exact `trialbridge-web` HTTPS origin (e.g., `https://<your-web-service>.onrender.com`). Never `*`. |
| `FRONTEND_BASE_URL` | Manual (`sync: false`) | Same origin as `trialbridge-web` for email links. |
| `EMAIL_PROVIDER` | Blueprint | `disabled` until SMTP is ready; set `smtp` once credentials are added. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | Manual secrets (`sync: false`) | STARTTLS SMTP credentials; never logged or committed. |
| `VECTOR_STORE_PROVIDER` | Blueprint | `auto` (or `chroma` when persistent disk + `chromadb` extra are installed). |

## `trialbridge-web`

| Variable | Source | Value / Notes |
|---|---|---|
| `NODE_VERSION` | Blueprint | `22.14.0` |
| `NODE_ENV` | Blueprint | `production` |
| `NEXT_TELEMETRY_DISABLED` | Blueprint | `1` |
| `NEXT_PUBLIC_API_BASE_URL` | Manual (`sync: false`) | Exact `trialbridge-api` HTTPS URL (no trailing slash). **Note:** The app uses `NEXT_PUBLIC_API_BASE_URL`, not `NEXT_PUBLIC_API_URL`. Never put secrets in `NEXT_PUBLIC_*` vars. |
