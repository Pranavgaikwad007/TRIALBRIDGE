# TrialBridge — Distributed Operations Architecture (Phase 19)

Phase 19 replaces Phase 18's process-local operational state with PostgreSQL-backed durable persistence shared across Render web services and background workers:

- `worker_heartbeats` — multi-worker identity & heartbeat state (`RUNNING` / `DELAYED` / `UNHEALTHY` / `MISSING`)
- `worker_job_executions` — durable job execution history
- `operational_incidents` & `operational_incident_events` — persistent incident lifecycle with immutable transition timeline
- `operational_alert_states` — transactional alert deduplication, cooldown, occurrence counting, and recovery state
- Instance-local HTTP metrics (`metrics`) remain explicitly separated from cluster-wide `shared_metrics` in `/api/v1/admin/operations/overview`.
