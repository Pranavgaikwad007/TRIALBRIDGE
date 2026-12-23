# TrialBridge — Phase 21 E2E Report

**Date:** 2026-12-23

## Playwright Browser Automation
- Config: `apps/web/playwright.config.ts`
- Smoke spec: `apps/web/e2e/trialbridge.spec.ts`
- `@playwright/test` & Chromium browser binary: **NOT INSTALLED** in this environment.
- **Browser E2E execution:** **NOT RUN**.

## API-Level End-to-End Verification
- Patient, coordinator, admin, IDOR, consent, enquiry, and suspended-institution workflows are verified at the FastAPI `TestClient` layer by `apps/api/tests/test_phase14_validation.py`, `test_research_network.py`, and `test_phase20_pilot_readiness.py` (see `PHASE_21_FINAL_VALIDATION_REPORT.md` for exact counts).
