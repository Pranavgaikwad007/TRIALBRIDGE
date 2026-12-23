# TrialBridge — Distributed Alerting (Phase 19)

- `DistributedAlertService` stores alert state in `operational_alert_states` keyed by `alert_key`.
- Atomic DB updates increment `occurrence_count`, suppress duplicate notifications during `cooldown_seconds`, re-notify after cooldown expiry, and track `resolved_at` recovery transitions.
- Alert payloads contain service/severity/key metadata only — never patient identifiers or medical records.
