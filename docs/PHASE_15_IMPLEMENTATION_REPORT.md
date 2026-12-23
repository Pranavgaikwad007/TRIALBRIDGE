# TrialBridge — Phase 15 Implementation Report

**Date:** 2026-12-23  
**Baseline:** `main` @ `9b35b1c` (Phase 14 release)

## 1. Completed in Phase 15

### Phase 13 Frontend Workflows (`apps/web`)
- Added typed API helper module `apps/web/src/lib/api/institution-endpoints.ts`.
- Updated `AppSidebar` / `AppMobileNav` in `apps/web/src/components/layout/app-shell.tsx` with links to `/app/enquiries`, `/app/institution`, and `/app/admin`.
- Created **Patient Enquiries** (`/app/enquiries`): consent-based enquiry submission (explicit consent checkbox required), enquiry list with status badges, coordinator response viewer, and enquiry withdrawal.
- Created **Research Centre Workspace** (`/app/institution`): institution registration (`PENDING_VERIFICATION`), verification-status gate, research site creation, site availability confirmation (`CONFIRMED_OPEN` / `CLOSED`), assigned enquiry inbox, acknowledge/close status updates, and coordinator response composer.
- Created **Admin Operations Console** (`/app/admin`): institution verification queue (verify / reject / suspend with optional note), registry integration status overview, and recent audit log viewer.

### Transactional Email Service (`apps/api`)
- Added `apps/api/app/services/email_service.py` supporting `disabled` (default), `console` (metadata-only logging; never logs raw tokens or message bodies), and `smtp` (STARTTLS, timeout, bounded retries).
- Added environment configuration fields in `apps/api/app/core/config.py`.
- Templates implemented for email verification, password reset, and staff invitations.
- Tested with deterministic mocked tests (`tests/test_phase15_infra.py`). **Live staging SMTP delivery not yet verified.**

### Distributed Rate Limiting & Dedicated Sync Worker (`apps/api`, `infrastructure`)
- Added `RedisRateLimiter` using an atomic Lua fixed-window counter with expiration and configurable `RATE_LIMIT_FAIL_OPEN` policy in `apps/api/app/core/middleware.py`.
- Added `redis>=5.0.0,<6.0.0` to `apps/api/requirements.txt`.
- Added dedicated single-process worker entrypoints `apps/api/app/worker.py` (`python -m app.worker`) and `scripts/run_sync_worker.py`.
- Updated `infrastructure/docker-compose.prod.yml` with `redis` service, API configured with `RATE_LIMIT_BACKEND=redis` + `SYNC_SCHEDULER_ENABLED=false`, and dedicated `sync-worker` service.

### Search & Registry Reliability
- Extended `GET /health/ready` in `apps/api/app/api/v1/health.py` to probe ChromaDB when `VECTOR_STORE_PROVIDER=chroma` and report skipped status otherwise.
- Added controlled read-only ClinicalTrials.gov API v2 smoke test script: `scripts/smoke_test_clinicaltrials.py`.
- Kept CTRI and WHO ICTRP strictly disabled (`PENDING_AUTHORIZED_ACCESS`).

### Playwright E2E Scaffolding (`apps/web`)
- Added `apps/web/playwright.config.ts` and `apps/web/e2e/trialbridge.spec.ts` covering core public/auth routes.
- Excluded `e2e` and `playwright.config.ts` from `tsconfig.json` so typecheck passes before `@playwright/test` is installed.

## 2. Verification Results

| Check | Result | Evidence |
|---|---|---|
| Backend `pytest` (`test_phase15_infra.py`, `test_phase14_validation.py`, `test_security_auth.py`) | **PASS** | `20 passed in 10.56s` |
| Backend `ruff check` (Phase 15 modified files) | **PASS** | `All checks passed!` |
| Frontend `tsc --noEmit` | **PASS** | Exit code `0` |
| Frontend `next lint` | **PASS** | `0 warnings`, `0 errors` |
| Frontend `vitest run` | **PASS** | `13 files passed`, `77 tests passed` |
| Frontend `next build` | **PASS** | Exit code `0`, `24` static pages generated (including `/app/admin`, `/app/enquiries`, `/app/institution`) |
| Docker daemon / image builds | **NOT RUN** | Docker Desktop daemon not running on this host (`npipe:////./pipe/dockerDesktopLinuxEngine` unavailable) |
| Live HTTPS staging deployment | **NOT RUN** | No staging host configured |
| Live SMTP delivery test | **NOT RUN** | No SMTP credentials configured |
| Playwright browser execution | **NOT RUN** | `@playwright/test` not installed in `apps/web/package.json` |
