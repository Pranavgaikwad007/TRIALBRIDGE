# TrialBridge — Security Assessment (Phase 14)

**Assessment Date:** 2026-12-23  
**Status:** Internal technical security review completed. **Not** an independent third-party penetration test or compliance certification.

## 1. Controls Reviewed

| Domain | Implementation | Status |
|---|---|---|
| Password hashing | Argon2id (`argon2-cffi`, `time_cost=2`, `memory_cost=65536`, `parallelism=2`) | Implemented |
| Password policy | Min 10 / max 128 chars, letter+digit, common-password blocklist, email check | Implemented |
| Token storage | Refresh, reset, and verification tokens stored as SHA-256 hex digests | Implemented |
| Access tokens | HS256 JWT (15-min default), validated `iss`/`exp`/`iat`/`sid`/`type`, DB session revocation check | Implemented |
| CSRF protection | Double-submit `tb_csrf` cookie + `X-CSRF-Token` header for cookie-auth unsafe requests | Implemented |
| Rate limiting | Sliding-window limiter on `/api/v1/auth/*` (in-memory, per process) | Implemented (single-worker only) |
| Request size limit | `MAX_REQUEST_BODY_BYTES=2MB` (HTTP 413) | Implemented |
| Security headers | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`, `HSTS` (prod) | Implemented |
| Error responses | Generic 500 handler in `main.py`; no stack traces exposed | Implemented |
| Logging redaction | `SensitiveDataFilter` redacts `api_key`, `authorization`, `password`, `secret`, `token` | Implemented |
| RBAC & Ownership | `PATIENT`, `CLINICAL_RESEARCHER` (requires active grant + consent), `ADMIN`, institution-scoped membership checks | Implemented |
| Consent withdrawal | Immediately revokes active `ResearcherPatientGrant` records | Implemented |
| Production config gate | `_validate_production_secrets()` fails closed on missing/weak secrets, dev-open flags, `*` CORS, dev tokens, dev DB password | Hardened in Phase 14 |

## 2. Findings Identified & Resolved in Phase 14

| ID | Severity | Finding | Resolution |
|---|---|---|---|
| SEC-14-01 | **HIGH** | `POST /api/v1/enquiries` (`InstitutionService.create_enquiry`) did not verify that `patient_profile_id` existed and belonged to the authenticated `patient_user_id` (IDOR). | Added strict ownership check; returns HTTP 404 when missing or owned by another user. Covered by `test_phase14_validation.py`. |
| SEC-14-02 | **HIGH** | `list_institution_enquiries`, `update_enquiry_status`, `respond_to_enquiry`, and staff access in `get_enquiry`/`get_enquiry_messages`/`get_enquiry_history` did not enforce `VERIFIED` institution status, allowing suspended institutions to continue reading/responding to enquiries. | Enforced `InstitutionVerificationStatus.VERIFIED` on all staff enquiry endpoints and service methods. Covered by `test_phase14_validation.py`. |
| SEC-14-03 | **HIGH (Ops/Build)** | `apps/api/requirements.txt` omitted `argon2-cffi`, `PyJWT`, and `cryptography`, causing production Docker builds to fail on import. | Added all three packages with version bounds to `apps/api/requirements.txt`. |
| SEC-14-04 | **MEDIUM** | `_validate_production_secrets()` did not enforce minimum JWT secret length or reject the default `trialbridge_dev_password` in `DATABASE_URL`. | Added `>= 32` char check for `AUTH_JWT_SECRET` and dev-password rejection in production/staging. |
| SEC-14-05 | **LOW** | Stale comments in `core/security.py` and `api/v1/patients.py` inaccurately claimed per-user identity was not implemented. | Updated docstrings to reflect Phase 08 enforcement accurately. |

## 3. Open Findings & Dependency Advisories

### Frontend Dependency Audit (`npm audit --audit-level=high` — measured 2026-12-23)
Reported **11 vulnerabilities** (4 moderate, 4 high, 3 critical), all requiring major breaking upgrades:
- `next` (transitive `postcss` — **high**): fix requires `next@16.5.3`.
- `zod` (**high** — memory exhaustion on oversized constrained collections): fix requires `zod@4.6.7`.
- `vitest` / `tinypool` / `@vitest/mocker` / `esbuild` (**critical/moderate**, dev/test-only dependencies): fix requires `vitest@5.1.2`.
- `jsdom` / `parse5` (**high**, dev/test-only dependency): fix requires `jsdom@31.3.0`.

> **Action required before public launch:** Plan a dedicated dependency upgrade sprint to migrate `zod` v4, `next` 16 (or patched 15.x release), `vitest`, and `jsdom`.

### Operational / Architectural Open Items
- **Distributed rate limiter:** Replace `InMemoryRateLimiter` with Redis-backed or gateway-level rate limiting before scaling beyond 1 API worker.
- **Email delivery:** Password reset, email verification, and staff invitation emails are not yet connected to a transactional email provider.
- **Independent pentest:** Required before onboarding real patients or sensitive clinical data.
