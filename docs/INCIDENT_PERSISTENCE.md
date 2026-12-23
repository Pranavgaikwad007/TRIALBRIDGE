# TrialBridge — Incident Persistence (Phase 19)

- Incidents persist in `operational_incidents` (Alembic `0008_distributed_operations`), strictly separate from patient medical records.
- Every status transition appends an immutable row to `operational_incident_events` inside the same database transaction.
- Supported transitions include `OPEN`, `ACKNOWLEDGED`, `INVESTIGATING`, `MITIGATED`, `RESOLVED`, and authorized reopen (`RESOLVED` → `OPEN`, clearing `resolved_at`).
- All endpoints under `/api/v1/admin/operations/incidents` require `UserRole.ADMIN`.
