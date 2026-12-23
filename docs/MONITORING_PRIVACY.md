# TrialBridge — Monitoring Privacy Controls (Phase 18)

## Enforced Controls
- **Log redaction (`SensitiveDataFilter` + `redact_sensitive_text`):** Redacts `api_key`, `authorization`, `cookie`, `set-cookie`, `password`, `passwd`, `smtp_password`, `secret`, `token`, `dsn`, and `Bearer` values.
- **Error-tracking scrubber (`scrub_event`):** Sets `send_default_pii=False`, drops `request.data` (body) and `request.cookies`, and redacts sensitive headers before forwarding events to Sentry.
- **Metrics safety:** Uses bounded route templates and status classes only — never raw query strings, patient IDs, or medical conditions as labels.
- **Protected endpoints:** `/api/v1/admin/operations/*` (including `/metrics`) requires `UserRole.ADMIN`.
- **Automated coverage:** `tests/test_phase18_observability.py`.
