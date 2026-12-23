# TrialBridge — Phase 20 Controlled Pilot Readiness Report (Consolidated)

**Date:** 2026-12-23  
**Branch:** `phase-20-controlled-pilot-readiness` (branched from `phase-19-distributed-operations` @ `91447b8`)

---

## 1. Formal Pilot GO / NO-GO Decision

> **Decision: `GO — SYNTHETIC-DATA PILOT`**  
> TrialBridge is sufficiently validated for a **supervised demonstration and controlled synthetic-data pilot evaluation** with designated stakeholders.  
> **Real-world clinical use / real patient medical record processing: `NO-GO`** until legal/DPDP Act 2023 counsel review, IEC/IRB approvals, independent penetration testing, live Render staging verification, SMTP delivery, and frontend major dependency upgrades are completed.

TrialBridge is an informational discovery and matching-support platform — **not** a diagnostic system, treatment recommendation system, or clinical eligibility authority.

---

## 2. Pre-Flight Cross-Phase Audit (Actual Verification Status)

| Phase | Scope | Verification Level |
|---|---|---|
| Phase 14 | Final audit, IDOR & verification fixes, Docker blockers fixed, E2E API test | Verified via integration tests (`353` backend tests passed at Phase 14 baseline) |
| Phase 15 | Phase 13 web UI (`/app/enquiries`, `/app/institution`, `/app/admin`), EmailService, RedisRateLimiter, dedicated worker | Implemented locally + verified via mocked unit tests; live SMTP/Redis/Docker **NOT RUN** |
| Phase 16 | `zod@4.6.7` + `@hookform/resolvers@5.2.2` upgrade, concurrent limiter tests, migration drill | Verified locally (`npm audit` `11` → `10`); `next@16`/`vitest@5`/`jsdom@31` deferred; Playwright **NOT RUN** |
| Phase 17 | Native Render Blueprint (`render.yaml`), `postgres://` URL normalization, Redis `/health/ready` probe | Configured locally + unit tested; live Render deploy **PENDING EXTERNAL CONFIGURATION** |
| Phase 18 | Structured JSON logging, redaction, error tracking, metrics, admin ops API & UI | Verified via integration & unit tests; Sentry/SMTP **PENDING EXTERNAL CONFIGURATION** |
| Phase 19 | Alembic `0008_distributed_operations`, persistent incidents/events, DB-backed alerts, multi-worker heartbeats, job history | Verified via SQLite integration tests & migration drill; live Render cross-container check **PENDING EXTERNAL CONFIGURATION** |
| Phase 20 | Privacy-safe pilot feedback API (`/api/v1/pilot/feedback`, `/api/v1/admin/operations/feedback`), explicit `pilot-readiness` endpoint | Verified via integration tests |

---

## 3. Patient & Research Centre Journey Matrix

| Step | Workflow | Result | Evidence |
|---|---|---|---|
| 1–2 | Register & authenticate | **PASS (API)** | `test_phase14_validation.py` |
| 3–4 | Privacy consent & synthetic profile | **PASS (API)** | `test_phase14_validation.py` |
| 5–9 | Hybrid search, filters, original criteria | **PASS (API)** | `test_phase14_validation.py` |
| 10 | Explainable matching (`MATCH` / `DOES_NOT_MATCH` / `UNKNOWN`) | **PASS (API)** | `test_phase14_validation.py`, `eval/latest_report.json` |
| 11–12 | Research centre discovery & verification states | **PASS (API)** | `test_phase14_validation.py`, `test_sites.py` |
| 13–16 | Consent-based enquiry, staff ack/response, patient tracking | **PASS (API)** | `test_phase14_validation.py`, `test_research_network.py` |
| 17 | Cross-patient IDOR & suspended institution lockout | **PASS (API)** | `test_phase14_validation.py` (`404` / `403`) |
| 18 | Consent withdrawal revoking researcher grants | **PASS (API)** | `test_security_auth.py` |
| 19 | Full browser E2E (Playwright Chromium) | **NOT RUN** | `@playwright/test` & Chromium not installed |

---

## 4. Trial Data Quality & AI Safety Summary
- **ClinicalTrials.gov API v2:** Operational connector with provenance (`registry_id`, `registry_source`, `registry_url`, `raw_status`, `content_hash`, `last_fetched_at`, `last_ingested_at`). Registry recruitment status is always separated from site-level availability.
- **CTRI & WHO ICTRP:** Strictly disabled (`PENDING_AUTHORIZED_ACCESS`). No CAPTCHA bypass or scraping.
- **AI Evaluation (`eval/latest_report.json`, dataset v1.0.0 — 6 trials, 8 queries, 6 extraction, 8 matching):**
  - Extraction accuracy: `3/6` (`50.0%`) — ambiguous/complex prose falls back to `UNPARSED` / `requires_review=True`.
  - Matching accuracy: `6/8` (`75.0%`), `UNKNOWN` rate `75.0%`.
  - **False-positive `MATCH` count: `0` (`0.0%`)**.
  - Clinical safety rule preserved: missing data is never treated as a negative finding; human clinical investigators retain final eligibility authority.

---

## 5. Research Institution Onboarding Checklist (Operational)
1. Institution submits registration (`PENDING_VERIFICATION`).
2. TrialBridge administrator independently verifies institutional identity, registration/accreditation, and authorised contact (never auto-verified).
3. Administrator approves via `POST /api/v1/admin/institutions/{id}/verify` (logged in audit events).
4. Verified institution admin invites authorised research coordinators.
5. Sites and trial associations are added; participant availability remains unverified until confirmed by authorised staff.
6. Non-compliant or compromised institutions are immediately suspended via `POST /api/v1/admin/institutions/{id}/suspend`.

---

## 6. Final Validation Matrix (Phase 20 Execution)

| Check | Status | Evidence |
|---|---|---|
| Backend `pytest` (Phases 14–20 suite: 6 files) | **PASS** | `22 passed in 31.81s` (`PYTEST=0`) |
| Backend `ruff check` (Phase 20 modified files) | **PASS** | `All checks passed!` (`RUFF=0`) |
| Frontend `tsc --noEmit` | **PASS** | Exit code `0` |
| Frontend `next lint` | **PASS** | `0 warnings, 0 errors` |
| Frontend `vitest run` | **PASS** | `13 files passed`, `77 tests passed` |
| Alembic migrations (`0001` → `0008`) | **PASS** | Verified in Phase 19 (`UP1=0`, `DOWN=0`, `UP2=0`) |
| Playwright browser E2E | **NOT RUN** | `@playwright/test` & Chromium not installed |
| Live Render deployment / cross-container worker heartbeat | **PENDING EXTERNAL CONFIGURATION** | No Render account access/credentials connected |
| Live PostgreSQL / Redis / SMTP verification | **PENDING EXTERNAL CONFIGURATION** | Requires Render Blueprint deploy & SMTP credentials |
| `npm audit` remaining advisories | **OPEN (10)** | `next@16` (`postcss`), dev-only `vitest@5` & `jsdom@31` |
| Legal/DPDP counsel review, IEC/IRB, external pentest | **PENDING** | Required before processing real patient records |

---

## 7. Pilot Support & Operations Procedures
Use the existing Phase 18 & 19 infrastructure (`docs/OPERATIONS_RUNBOOK.md`, `docs/ALERTING_AND_ESCALATION.md`, `docs/INCIDENT_MANAGEMENT.md`, `docs/RENDER_ROLLBACK_AND_RECOVERY.md`). Collect non-medical stakeholder feedback via `POST /api/v1/pilot/feedback` and review via `GET /api/v1/admin/operations/feedback`. Monitor explicit states (`READY`, `NEEDS_ATTENTION`, `BLOCKED`, `NOT_VERIFIED`) via `GET /api/v1/admin/operations/pilot-readiness`.
