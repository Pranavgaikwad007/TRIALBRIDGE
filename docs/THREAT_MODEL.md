# TrialBridge Threat Model (Phase 08)

| Threat | Vector | Mitigation Implemented | Residual Risk / Follow-up |
| --- | --- | --- | --- |
| **Brute-force / credential stuffing** | Repeated login attempts | Argon2id slow hashing, per-account lockout (`failed_login_attempts` / `locked_until`), sliding-window rate limiting on `/api/v1/auth/*` | Replace in-process limiter with distributed Redis/edge limiter in production. |
| **IDOR / cross-account data access** | Modifying `patient_id` or `evaluation_id` in URL | Backend `can_access_patient_profile()` checks `owner_user_id == current.user.id`; denied access audited | Keep ownership checks on every future patient-scoped route. |
| **Privilege escalation** | Self-registration as admin or calling admin endpoints | Registration always assigns `PATIENT`; admin routes enforce `require_roles(UserRole.ADMIN)` | Periodically review admin role assignments via `audit_events`. |
| **Unauthorized researcher access** | Researcher querying arbitrary patient profiles | `CLINICAL_RESEARCHER` requires **both** active `ResearcherPatientGrant` and active `RESEARCH_SHARING` consent | Add automated expiry/renewal reminders for grants. |
| **Refresh token theft / replay** | Reusing a stolen refresh token | Hashed opaque tokens, single-use rotation, family-wide revocation on reuse detection | Add anomaly alerting on `auth.refresh_reuse` audit events. |
| **CSRF on cookie sessions** | Cross-site unsafe requests | `SameSite=Lax` HttpOnly cookies + double-submit `X-CSRF-Token` header verification | Use `SameSite=Strict` where cross-site flows allow. |
| **Account enumeration** | Password reset probing | Identical response message for registered and unregistered emails | Add response-timing normalization if exposed to high-risk traffic. |
| **Sensitive data leakage in logs/errors** | Exceptions or debug payloads exposing medical/auth data | `redact_sensitive_mapping()`, generic 500 handler, no tokens/passwords in audit events | Verify log aggregation pipeline masking in production. |
| **XSS token theft** | JavaScript reading long-lived tokens | Access/refresh tokens stored in `HttpOnly` cookies (never `localStorage`) | Add a strict Content-Security-Policy header at the web proxy. |
| **DoS via huge payloads** | Oversized JSON request bodies | `MAX_REQUEST_BODY_BYTES` middleware returns HTTP 413 | Enforce matching limit at reverse proxy / WAF. |
