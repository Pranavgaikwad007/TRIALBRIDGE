# TrialBridge — Final Release Notes (`v0.9.0-rc.1`)

**Release Candidate Date:** 2026-12-23  
**Branch:** `phase-23-final-release-project-closure`  
**Status:** `ENGINEERING COMPLETE — EXTERNAL DEPLOYMENT BLOCKED`  
**Clinical Status:** **Not approved for real-world clinical use or real patient medical record processing.**

## Summary
This release candidate consolidates Phases 01–23 of TrialBridge, an India-first AI-powered clinical trial discovery and patient-to-trial matching-support platform.

## Highlights (Phases 14–23)
- **Security Hardening:** Fixed cross-patient enquiry IDOR (`create_enquiry`), enforced `VERIFIED` institution checks across all staff enquiry routes, added `AUTH_JWT_SECRET >= 32` and dev-password rejection in production/staging, fixed `Bearer` token redaction ordering, fixed `/api/v1/evaluation/latest` path bug, and upgraded `zod` (`3.25.76` → `4.6.7`) + `@hookform/resolvers` (`3.10.0` → `5.2.2`).
- **Clinical Research Network UI (`apps/web`):** Added `/app/enquiries`, `/app/institution`, and `/app/admin` screens backed by existing RBAC/verification APIs.
- **Transactional Email & Distributed Rate Limiting:** Added `EmailService` (`disabled`/`console`/`smtp`) and atomic Lua `RedisRateLimiter` with fail-closed default.
- **Native Render Deployment:** Added `render.yaml` (`trialbridge-web`, `trialbridge-api`, `trialbridge-db`, `trialbridge-redis`, `trialbridge-sync-worker`), `postgres://` → `postgresql+psycopg://` auto-normalization, and `/health/ready` DB + Redis + ChromaDB probes.
- **Observability & Distributed Operations:** Structured JSON logging, `X-Request-ID`/`X-Correlation-ID` propagation, optional privacy-scrubbed Sentry integration, bounded Prometheus metrics, Alembic `0008_distributed_operations`, multi-worker heartbeats, job history, persistent incidents with immutable event timelines, DB-backed alert deduplication, pilot feedback API, and explicit `pilot-readiness` endpoint.
- **Reproducible Synthetic Demo:** Added idempotent `scripts/seed_demo.py` with clearly labelled `[DEMO — SYNTHETIC]` accounts and records.

## Known Limitations & External Blockers
- Live Render deployment, live PostgreSQL/Redis cross-service checks, live SMTP delivery, and PostgreSQL backup/restore drill require external credentials/services.
- `@playwright/test` & Chromium browser binary are not installed; browser E2E execution is `NOT RUN`.
- `npm audit` reports 10 major-version advisories (`next@16`, dev-only `vitest@5` & `jsdom@31`).
- CTRI and WHO ICTRP integrations remain compliant non-operational placeholders (`PENDING_AUTHORIZED_ACCESS`).
- Legal/DPDP Act 2023 counsel review, IEC/IRB approvals, and independent penetration testing are required prior to real patient records.

## Rollback Procedure
- On Render: Dashboard → affected service → **Events** → **Rollback to this deploy**.
- Database: prefer forward-fix migrations; only downgrade explicitly verified reversible revisions.
