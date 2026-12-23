# TrialBridge — Phase 15 Pilot Checklist

Use this checklist before enabling a supervised synthetic-data pilot.

## Completed Locally
- [x] Phase 13 frontend workflows built (`/app/enquiries`, `/app/institution`, `/app/admin`)
- [x] Transactional `EmailService` implemented with safe token handling and mocked retry tests
- [x] Atomic `RedisRateLimiter` implemented with fail-closed default and unit tests
- [x] Dedicated single-process sync worker (`python -m app.worker`) configured in `docker-compose.prod.yml`
- [x] `/health/ready` extended with optional ChromaDB connectivity probe
- [x] Read-only ClinicalTrials.gov smoke test script added (`scripts/smoke_test_clinicaltrials.py`)
- [x] Playwright config & core smoke spec scaffolded (`apps/web/playwright.config.ts`, `apps/web/e2e/trialbridge.spec.ts`)
- [x] Frontend `typecheck`, `lint`, `vitest` (77 tests), and `next build` (24 pages) verified passing
- [x] Backend Phase 15, Phase 14, and security tests (20 tests) verified passing; `ruff` clean on modified files
- [x] Frontend dependency advisories audited and formally dispositioned

## Remaining Release Blockers (External Infrastructure / Approvals)
- [ ] Start Docker daemon and verify `docker build` for `apps/api` and `apps/web`
- [ ] Deploy to dedicated HTTPS staging environment (PostgreSQL + Redis + API + sync-worker + Web + Caddy)
- [ ] Run Alembic migrations, backup/restore drill, and rollback test against staging PostgreSQL
- [ ] Configure real SMTP credentials and verify email verification / password reset / staff invite delivery in staging
- [ ] Install `@playwright/test` + Chromium and run E2E suite against running staging stack
- [ ] Upgrade `zod` v4 and `next` 16 (and dev deps `vitest`/`jsdom`) in a dedicated PR
- [ ] Complete independent security assessment, legal/DPDP Act 2023 counsel review, and IEC/IRB approvals before any real patient data is processed
