# TrialBridge — Alerting and Escalation (Phase 18)

`AlertingService` (`apps/api/app/services/operations_service.py`) provides:
- **Deduplication & cooldown:** Suppresses repeat alerts for the same `alert_key` inside `cooldown_seconds` (default `300s`).
- **Recovery notifications:** `resolve()` emits a `RECOVERY` event only when the alert was previously active.
- **Safe payloads:** Alert summaries contain service/severity/key metadata only — never patient identifiers or medical prose.

## Severity Escalation
| Severity | Example Conditions | Target Response |
|---|---|---|
| `SEV-1` | Suspected patient data exposure, DB/Redis total outage, auth bypass | Immediate page / on-call lead |
| `SEV-2` | Elevated 5xx rate, repeated sync failures, missing worker heartbeat | Within 1 hour |
| `SEV-3` | Single registry sync delay, degraded search component | Same business day |
| `SEV-4` | Minor non-blocking operational warnings | Next sprint |
