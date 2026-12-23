# TrialBridge — Phase 15 Security Review

**Date:** 2026-12-23

## 1. Frontend Dependency Security Disposition (`npm audit --audit-level=high`)

Measured summary: `11 vulnerabilities` (`0 info`, `0 low`, `4 moderate`, `4 high`, `3 critical`).  
**Every single advisory reports `isSemVerMajor: true`**, requiring a major breaking upgrade. Per Phase 15 instructions, `npm audit fix --force` was **not** run blindly.

| Package | Severity | Vulnerable Range | Exposure | Upgrade Path | Disposition |
|---|---|---|---|---|---|
| `zod` | HIGH | `<4.6.6` | Runtime (form validation) | `zod@4.6.7` (major) | **Open — High.** Requires migrating `onboarding-schema.ts` and `@hookform/resolvers` in a dedicated upgrade PR. |
| `next` / `postcss` | MODERATE / HIGH | `postcss <=8.5.22` | Runtime/build | `next@16.5.3` (major) | **Open — High.** Requires verifying React 19 / `next-intl` / App Router compatibility in a dedicated upgrade PR. |
| `vitest` / `tinypool` / `vite` / `vite-node` / `@vitest/mocker` / `esbuild` | CRITICAL / MODERATE | `vitest <=4.1.10` | **Dev/test only** (not shipped in production runtime bundle) | `vitest@5.1.2` (major) | **Dispositioned for Pilot.** Upgrade in dedicated dev-tooling PR; never expose dev servers to untrusted networks. |
| `jsdom` / `parse5` | HIGH | `jsdom 20.0.0–27.0.0` | **Dev/test only** (not shipped in production runtime bundle) | `jsdom@31.3.0` (major) | **Dispositioned for Pilot.** Upgrade alongside `vitest`. |

## 2. Phase 15 Security Controls Added
- **No raw tokens logged:** `EmailService` console mode logs only template name and provider, verified by `test_email_service_console_never_logs_raw_token`.
- **Shared atomic rate limiting:** `RedisRateLimiter` executes an atomic Lua `INCR` + `EXPIRE` script with explicit fail-closed default (`RATE_LIMIT_FAIL_OPEN=false`).
- **UI never substitutes for backend auth:** `/app/institution` and `/app/admin` rely strictly on backend JWT + RBAC + `VERIFIED` institution checks.
- **No weakened controls:** Existing Argon2id, JWT revocation, CSRF, IDOR, and consent-withdrawal grant revocation remain intact.

## 3. Compliance Disclaimer
TrialBridge does **not** claim DPDP Act 2023, HIPAA, or GDPR compliance, nor independent penetration-test certification.
