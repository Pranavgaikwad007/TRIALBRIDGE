# TrialBridge — Incident Management (Phase 18)

Operational incidents are managed separately from patient medical records via `/api/v1/admin/operations/incidents` (`ADMIN` role only):

- **Severities:** `SEV-1`, `SEV-2`, `SEV-3`, `SEV-4`
- **Statuses:** `OPEN` → `ACKNOWLEDGED` (auto-stamps `acknowledged_at`) → `INVESTIGATING` → `MITIGATED` → `RESOLVED` (auto-stamps `resolved_at`)
- **Fields:** `incident_id`, `title`, `severity`, `affected_service`, `description`, `detected_at`, `acknowledged_at`, `resolved_at`, `assigned_operator`, `status`, `resolution_notes`.

## Limitations
The current `IncidentStore` is in-process memory (suitable for pilot drills and API workflow validation). Persist incidents to PostgreSQL before scaling to multi-replica production operations.
