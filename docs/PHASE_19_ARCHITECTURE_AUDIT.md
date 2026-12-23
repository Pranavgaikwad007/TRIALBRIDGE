# TrialBridge — Phase 19 Architecture Audit

**Date:** 2026-12-23  
**Branch:** `phase-19-distributed-operations` (from `phase-18-observability-pilot-operations` @ `0dfb0f6`)

## Process-Local / Single-Host State Identified in Phase 18

| Component | Phase 18 Storage | Distributed Risk | Phase 19 Replacement |
|---|---|---|---|
| Worker heartbeat | `.worker_heartbeat.json` local file | Separate Render containers cannot share local disk | Redis TTL heartbeat key (`tb:worker:hb:<worker_id>`) + durable PostgreSQL `worker_heartbeats` table |
| Incident management | In-memory `IncidentStore` | Lost on restart; invisible across API replicas | PostgreSQL `operational_incidents` + immutable `operational_incident_events` |
| Alert deduplication | In-memory `AlertingService` | Multiple API replicas send duplicate alerts; lost on restart | PostgreSQL `operational_alert_states` with transactional deduplication & cooldown |
| Worker job history | Logs only (plus `sync_runs`) | No per-worker durable job tracking | PostgreSQL `worker_job_executions` table with indexes |
| HTTP operational metrics | Process-local `OperationalMetrics` | Local counters do not equal cluster totals | Clearly split into `instance_local` vs `shared` metrics in API responses |
