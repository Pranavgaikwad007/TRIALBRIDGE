# TrialBridge — Phase 16 Security Review

**Date:** 2026-12-23

## 1. Findings Summary

| ID | Severity | Area | Status | Notes |
|---|---|---|---|---|
| SEC-16-01 | **HIGH** | `zod@3.25.76` DoS (`GHSA-mrhx-c7xc-m3w5`) | **FIXED** | Upgraded to `zod@4.6.7` + `@hookform/resolvers@5.2.2`; verified with `typecheck` and `vitest`. |
| SEC-16-02 | **HIGH** | `next@15.5.31` bundled `postcss@8.4.31` | **OPEN** | Requires `next@16.5.3` major migration. Top-level `postcss@8.5.35` is already patched. |
| SEC-16-03 | **CRITICAL (Dev)** | `vitest@2.1.9` / `tinypool@1.1.1` / `vite@5.4.21` | **DISPOSITIONED** | Dev/test-only; not shipped in runtime Docker image. Upgrade in dedicated PR. |
| SEC-16-04 | **HIGH (Dev)** | `jsdom@25.0.1` / `parse5@7.3.0` | **DISPOSITIONED** | Dev/test-only; `jsdom@31.3.0` requires Node >=22.22.2 (Dockerfile is Node 20). |
| SEC-16-05 | **MEDIUM** | Live Redis, PostgreSQL, SMTP, Docker builds | **BLOCKED** | Not runnable on local host without Docker daemon / staging infrastructure. |
| SEC-16-06 | **LOW** | Repo-wide `ruff` style lint (`86` pre-existing warnings) | **OPEN** | Non-security style debt (`E501`/`I001`). Phase 14–16 touched files are clean. |

## 2. Unchanged Verified Controls
- Argon2id password hashing + lockout + SHA-256 hashed tokens
- HS256 JWT + DB session revocation + double-submit CSRF
- Patient IDOR checks (`can_access_patient_profile` + `create_enquiry` ownership check)
- Institution `VERIFIED` status gate on all staff enquiry endpoints
- Consent withdrawal immediately revoking active researcher grants
- Production secret validation gate (`AUTH_JWT_SECRET >= 32` chars, rejects default dev DB password)

## 3. Compliance Disclaimer
This is an internal engineering security review — **not** an independent penetration test or DPDP Act 2023 / HIPAA / GDPR compliance certification.
