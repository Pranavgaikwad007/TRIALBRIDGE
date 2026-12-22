# TrialBridge Security Architecture (Phase 08)

> **Not a compliance claim.** This document describes implemented technical controls and known gaps. It does **not** certify compliance with India's DPDP Act, HIPAA, GDPR, SOC 2, or any regulatory standard without an independent legal and technical assessment.

## Authentication Architecture

- **Password hashing:** Argon2id (`argon2-cffi`, `time_cost=2`, `memory_cost=65536`, `parallelism=2`). Plain-text passwords are never stored or logged.
- **Password policy:** 10–128 characters, letters and numbers required, common weak passwords and email local-part rejected.
- **Access tokens:** Short-lived HS256 JWTs (`AUTH_ACCESS_TOKEN_MINUTES`, default 15 min) carrying only `sub`, `role`, `sid`, `type`, `iss`, `jti`, `iat`, `exp`.
- **Refresh tokens:** Opaque `secrets.token_urlsafe(32)` tokens stored exclusively as SHA-256 digests in `auth_sessions`. Every refresh rotates the token; replaying a rotated token revokes the entire `token_family_id`.
- **Browser cookies:** `HttpOnly`, `SameSite=Lax` (configurable) cookies (`tb_access`, `tb_refresh`) with `Secure` enforced in production, paired with a double-submit `X-CSRF-Token` header for unsafe HTTP methods.
- **Brute-force protection:** Account lockout (`AUTH_MAX_FAILED_LOGINS`, default 5; `AUTH_LOCKOUT_MINUTES`, default 15) plus sliding-window rate limiting on `/api/v1/auth/*`.
- **Password recovery:** Generic response message so email registration status is never leaked. Reset and email-verification tokens are single-use SHA-256 digests.

## Authorization & RBAC

Enforced strictly on the backend (frontend visibility is never treated as authorization):

| Role | Scope |
| --- | --- |
| `PATIENT` | Own account, own consent, own patient profiles & match evaluations (`owner_user_id == user.id`). |
| `ADMIN` | Platform operations, audit log review, role assignment, researcher grant management. |
| `CLINICAL_RESEARCHER` | No blanket access. May view a specific profile only with **both** an active `ResearcherPatientGrant` and active `RESEARCH_SHARING` consent. |
| `SYSTEM_SERVICE` | Scoped background synchronization and indexing via dedicated API keys (`X-Admin-API-Key`). |

Legacy `X-Patient-API-Key` access remains separated and fail-closed for backward compatibility with existing integrations.

## API Security Controls

- Security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cache-Control: no-store`, and HSTS in production.
- Request body size limit (`MAX_REQUEST_BODY_BYTES`, default 2 MiB).
- Safe CORS configuration (wildcard `*` stripped in production; explicit header allowlist).
- Generic 500 error responses (no stack traces or medical data leaked).
- SQLAlchemy parameterized queries throughout.

## Encryption & Secrets

- TLS is required in production for data in transit (terminated at reverse proxy / load balancer).
- Optional field-level encryption utility uses Fernet (AES-128-CBC + HMAC-SHA256) with `FIELD_ENCRYPTION_KEY` from the environment.
- No encryption claim is made for the entire database or third-party backups unless configured at the infrastructure layer.
- Production **fails closed** if `AUTH_JWT_SECRET` is missing.

## Audit Logging

Append-only `audit_events` captures: actor id/role, action, resource type/id, outcome (`SUCCESS`/`FAILURE`/`DENIED`), redacted authorization context, and timestamp. Covered events: registration, login, failed login, lockout, logout, refresh reuse, password change/reset, email verification, profile create/read/match, evaluation read, consent updates, role changes, researcher grants, and deletion requests.

## Deployment Requirements Still Needed Before Production

- Configure strong random `AUTH_JWT_SECRET` and `FIELD_ENCRYPTION_KEY` in a managed secrets store.
- Enforce HTTPS/TLS and `AUTH_COOKIE_SECURE=true`.
- Replace in-process rate limiter with a shared Redis/gateway rate limiter for multi-worker deployments.
- Restrict database user privileges (e.g., append-only permissions on `audit_events` and `consent_records`).
- Complete an independent penetration test and legal privacy review.
