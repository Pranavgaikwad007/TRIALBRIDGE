# TrialBridge — Phase 15 Implementation Plan

**Created:** 2026-12-23  
**Objective:** Close the highest-priority pilot-readiness gaps identified in Phase 14 without adding unvalidated clinical features or claiming premature compliance/clinical authority.

## Scope & Sequencing

1. **Frontend Dependency Security (`apps/web`)**
   - Review all advisories reported by `npm audit --audit-level=high` (`next`, `zod`, `vitest`, `tinypool`, `@vitest/mocker`, `esbuild`, `jsdom`, `parse5`).
   - Document exact upgrade feasibility, apply safe non-breaking updates if available, and formally disposition any remaining major-version breaking upgrades (`next@16`, `zod@4`, `vitest@5`, `jsdom@31`) rather than blindly running `npm audit fix --force`.

2. **Phase 13 Frontend Workflows (`apps/web`)**
   - Add typed API client helpers for Phase 13 institution, site availability, enquiry, and admin endpoints in `apps/web/src/lib/api/endpoints.ts`.
   - Build clean, accessible UI pages following the existing TrialBridge design system (warm white, deep navy/teal, restrained green):
     - **Patient Enquiries:** `/app/enquiries` — view submitted enquiries, status, messages/responses, submit a consent-based enquiry, withdraw enquiry.
     - **Institution Coordinator Console:** `/app/institution` — register institution, view verification status, manage research sites & availability status (verified institutions only), view assigned enquiry inbox, update status, send responses, inspect status history.
     - **Admin Verification & Operations Console:** `/app/admin` — review pending/verified/suspended institutions, verify/reject/suspend actions, inspect recent audit events.
   - Update `AppSidebar` / `AppMobileNav` navigation links and add enquiry entry point on centre detail page.

3. **Transactional Email Integration (`apps/api`)**
   - Add configurable `EmailService` (`app/services/email_service.py`) supporting `disabled` (no-op dev/test), `console` (safe metadata log without raw tokens), and `smtp` (TLS/STARTTLS SMTP with retry & timeout).
   - Wire into email verification, password reset, and staff invitation flows while keeping raw tokens out of logs and persisting only SHA-256 hashes.
   - Add deterministic mocked unit tests (`tests/test_email_service.py`).
   - *Live delivery verification:* Marked **PENDING** until staging SMTP credentials are provided.

4. **Distributed Rate Limiting & Dedicated Sync Worker (`apps/api`, `infrastructure`)**
   - Add pluggable rate limiter backend in `app/core/middleware.py`: `memory` (default single-worker dev/test) and `redis` (atomic sliding-window / fixed-window script via `redis` URL when `REDIS_URL` is set, with fail-open/fail-closed configurable policy).
   - Add `scripts/run_sync_worker.py` dedicated single-process scheduler entrypoint.
   - Update `infrastructure/docker-compose.yml` & `infrastructure/docker-compose.prod.yml` to include `redis` and a dedicated `sync-worker` service (with `SYNC_SCHEDULER_ENABLED=false` on API replicas).
   - Add unit tests for the Redis/fallback rate limiter (`tests/test_rate_limiter.py`).

5. **Search & Registry Reliability (`apps/api`)**
   - Extend `GET /health/ready` to optionally probe ChromaDB when `VECTOR_STORE_PROVIDER=chroma`.
   - Add controlled ClinicalTrials.gov smoke test script (`scripts/smoke_test_clinicaltrials.py`).
   - Keep CTRI and WHO ICTRP strictly disabled (`PENDING_AUTHORIZED_ACCESS`).

6. **Browser E2E Testing Setup (`apps/web`)**
   - Add Playwright config (`playwright.config.ts`) and core E2E spec structure covering authentication, trial discovery, matching, enquiries, institution coordinator, admin verification, and consent withdrawal.
   - Report clearly whether Playwright browser binaries are available in this environment.

7. **Docker, Verification & Phase 15 Reports**
   - Run all available checks: backend `pytest`, `ruff`, frontend `typecheck`, `lint`, `vitest`, `next build`, `npm audit`, Alembic migrations, and Docker image builds (if Docker daemon is running).
   - Write:
     - `docs/PHASE_15_IMPLEMENTATION_REPORT.md`
     - `docs/PHASE_15_SECURITY_REVIEW.md`
     - `docs/PHASE_15_DEPLOYMENT_REPORT.md`
     - `docs/PHASE_15_PILOT_CHECKLIST.md`
