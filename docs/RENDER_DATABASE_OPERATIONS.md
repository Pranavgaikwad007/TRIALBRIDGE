# TrialBridge — Render Database Operations

## 1. Connectivity & Migrations
- `trialbridge-api` uses `trialbridge-db`'s **internal** connection string via `fromDatabase`.
- `Settings.normalize_database_url` converts Render's `postgres://` or `postgresql://` scheme to `postgresql+psycopg://` for SQLAlchemy 2.x + `psycopg` v3.
- Migrations run automatically before traffic cutover via Render `preDeployCommand: alembic upgrade head` on `trialbridge-api`.
- Never run destructive migrations automatically. Always test `upgrade` / `downgrade` on an isolated database before deploying.

## 2. Backup & Restore
- Enable Render PostgreSQL managed daily backups / Point-in-Time Recovery (PITR) on compatible plans.
- For manual encrypted off-host backups, use `scripts/backup_postgres.sh` with the external/authorized connection string from a secure operator workstation (never commit dumps).
- Restore drill procedure: restore into a **new isolated** PostgreSQL database using `scripts/restore_postgres.sh`, run `alembic current`, verify row counts across `trials`, `trial_locations`, `user_accounts`, and `patient_enquiries`, and confirm `GET /health/ready` returns `200`.
