# TrialBridge — Phase 16 E2E Test Report

**Date:** 2026-12-23

## 1. Browser Installation Status
- `@playwright/test`: **NOT INSTALLED** in `apps/web/package.json`
- Chromium browser binary: **NOT INSTALLED** in this environment
- Playwright config & smoke spec scaffolded in Phase 15: `apps/web/playwright.config.ts`, `apps/web/e2e/trialbridge.spec.ts`

## 2. Execution Result
- **Playwright browser E2E suite:** **NOT RUN** (requires installing `@playwright/test` + Chromium and running live API + Web servers).

## 3. API-Level End-to-End Coverage Verified (PASS)
In lieu of live browser execution, the full authenticated patient-to-institution workflow is covered and verified by `apps/api/tests/test_phase14_validation.py` (`4 passed`):
- Registration & login (patient A, patient B, institution coordinator, admin)
- Sourced patient profile creation & hybrid search
- Trial detail & original eligibility criteria preservation
- Explainable match evaluation (`MATCH` / `DOES_NOT_MATCH` / `UNKNOWN`)
- Research centre discovery
- Institution registration (`PENDING_VERIFICATION`), admin verification, site creation
- Cross-patient IDOR rejection (`404`)
- Consent-based enquiry submission, coordinator acknowledgement, response, patient tracking
- Admin suspension locking out all 6 staff enquiry endpoints (`403`)
