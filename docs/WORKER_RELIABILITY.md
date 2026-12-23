# TrialBridge — Worker Reliability (Phase 18)

- Entrypoint: `python -m app.worker` (`apps/api/app/worker.py`).
- Sole scheduler guarantee: `SYNC_SCHEDULER_ENABLED=true` on `trialbridge-sync-worker`; `SYNC_SCHEDULER_ENABLED=false` on `trialbridge-api`.
- Graceful shutdown: handles `SIGTERM` and `SIGINT`, writes a final `scheduler_running=False` heartbeat, and shuts down APScheduler cleanly.
- Heartbeat classification (`read_worker_heartbeat`):
  - `RUNNING`: `scheduler_running=True` and age `<= 120s`
  - `DELAYED`: `scheduler_running=True` and age `120–300s`
  - `UNHEALTHY`: `scheduler_running=False` or age `> 300s`
  - `MISSING`: no heartbeat file recorded yet
- **Multi-service note:** On Render where the API and worker run in separate containers with isolated ephemeral filesystems, move heartbeat storage to PostgreSQL or Redis (`trialbridge-redis`) so the API can read the worker's live heartbeat across containers.
