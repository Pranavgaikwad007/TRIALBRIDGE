# TrialBridge — Cross-Service Validation Guide (Phase 19)

Once deployed to Render (`render.yaml`):
1. Confirm `trialbridge-sync-worker` writes a row to `worker_heartbeats` and `GET /api/v1/admin/operations/worker-health` on `trialbridge-api` returns `status: "RUNNING"`.
2. Stop/restart `trialbridge-sync-worker` and verify the API reports `UNHEALTHY` → `RUNNING` without redeploying the API.
3. Create an incident via `trialbridge-api`, restart the API service, and confirm the incident and its event timeline remain intact.
4. Emit the same `alert_key` twice within cooldown and verify only one notification fires while `occurrence_count` increments to `2`.
