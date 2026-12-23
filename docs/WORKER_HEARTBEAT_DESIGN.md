# TrialBridge — Worker Heartbeat Design (Phase 19)

- Each worker derives a stable unique `worker_id` (`RENDER_INSTANCE_ID` when available, otherwise `<hostname>-<short-uuid>`).
- Heartbeats upsert every 30 seconds into `worker_heartbeats` so separate Render API instances read accurate health without shared local filesystems.
- On graceful shutdown (`SIGTERM` / `SIGINT`), the worker writes `scheduler_running=False`.
- Classification thresholds: `RUNNING` (`<= 120s`), `DELAYED` (`120–300s`), `UNHEALTHY` (`> 300s` or `scheduler_running=False`), `MISSING` (no record).
