# TrialBridge — Render Worker Operations

- **Service:** `trialbridge-sync-worker` (`type: worker`, `runtime: python`, `rootDir: apps/api`)
- **Command:** `python -m app.worker`
- **Schedule isolation:** `SYNC_SCHEDULER_ENABLED=true` on `trialbridge-sync-worker` and `SYNC_SCHEDULER_ENABLED=false` on `trialbridge-api` (even when `trialbridge-api` runs multiple Uvicorn workers or replicas).
- **Idempotency & retries:** ClinicalTrials.gov sync uses `content_hash` and unique constraints (`uq_trials_source_registry_id`, `uq_trial_location_site_key`). CTRI and WHO ICTRP remain disabled (`PENDING_AUTHORIZED_ACCESS`).
- **Graceful shutdown:** `app/worker.py` handles `SIGTERM` and `SIGINT`, shutting down APScheduler cleanly before exit.
- **Monitoring:** Inspect worker logs and `GET /api/v1/admin/sync/status`, `/history`, `/errors`.
