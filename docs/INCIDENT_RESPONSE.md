# TrialBridge — Incident Response Procedure (Phase 14)

## 1. Severity Classification
- **SEV-1 (Critical):** Suspected unauthorized exposure of patient/personal data, credential compromise, active exploitation, or full platform outage.
- **SEV-2 (High):** Auth/RBAC malfunction, suspended institution retaining access, corrupted registry sync, or prolonged search/matching outage.
- **SEV-3 (Medium):** Single-component degradation (e.g., semantic index stale, delayed sync run).
- **SEV-4 (Low):** Cosmetic UI defects, non-blocking documentation or tooling issues.

## 2. Immediate Containment (SEV-1 / SEV-2)
1. **Preserve evidence:** Capture container logs, `audit_events`, and timestamps. Do **not** print passwords, tokens, or medical details in incident tickets.
2. **Isolate affected actor/institution:**
   - Suspend institution immediately: `POST /api/v1/admin/institutions/{id}/suspend`.
   - Revoke compromised user sessions via database/admin action.
3. **Rotate compromised secrets:** Rotate `AUTH_JWT_SECRET`, `ADMIN_API_KEY`, `PATIENT_DATA_API_KEY`, or `FIELD_ENCRYPTION_KEY` and restart API services.
4. **Pause ingestion/matching if needed:** Set `MATCHING_ENABLED=false` or `SYNC_SCHEDULER_ENABLED=false`.

## 3. Investigation & Remediation
- Identify root cause, affected time window, and impacted user/institution IDs.
- Apply fix, add a regression test, and verify with full test suite (`pytest`, `ruff`, `vitest`, `typecheck`, `build`).
- Consult legal/privacy counsel regarding any mandatory notification obligations (including applicable DPDP Act 2023 rules in force).

## 4. Recovery & Post-Incident Review
- Restore service via pinned container image or verified backup (`docs/BACKUP_AND_RECOVERY.md`).
- Confirm `/health/live`, `/health/ready`, and key audit workflows.
- Document timeline, root cause, corrective actions, and owners within 5 business days.
