# TrialBridge — Controlled Pilot Readiness Plan (Phase 14)

**Status:** **NOT approved for public launch or real-world clinical use.**  
**Intended Scope:** Limited, supervised pilot using synthetic data first, transitioning to consented adult participants only after all prerequisite approvals are obtained.

## 1. Milestone Classification

| Milestone | Status | Notes |
|---|---|---|
| 1. Development complete | **Partial (Backend Complete / Frontend Partial)** | Backend Phases 01–13 complete. Frontend lacks Phase 13 enquiry/institution/admin UI screens. |
| 2. Technically validated | **Partial** | Unit/integration/build/migration checks pass. No Playwright browser E2E suite; no live staging deploy test. |
| 3. Security reviewed | **Internal Review Done** | 2 high-severity IDOR/verification bugs & Docker blockers fixed in Phase 14. External pentest still pending. |
| 4. Pilot-ready | **Conditional (Synthetic / Supervised API Pilot Only)** | Requires resolving frontend dependency advisories, adding email delivery, and deploying HTTPS staging before real users. |
| 5. Approved for real-world clinical use | **NOT APPROVED** | Requires IEC/IRB, legal/DPDP counsel sign-off, external security audit, and clinical validation study. |

## 2. Pilot Participants
- **Verified research institutions** approved via `docs/INSTITUTION_VERIFICATION_SOP.md`
- **Authorised research coordinators** with active institution memberships
- **Consenting adult participants** (no minors/vulnerable adults in pilot)
- **Designated TrialBridge administrators**

## 3. Pilot Scope
- Clinical trial discovery (hybrid + keyword search, filters)
- Research centre discovery (location/radius, verification badges)
- Explainable potential matching (`MATCH` / `DOES_NOT_MATCH` / `UNKNOWN` with original criteria)
- Consent-based patient enquiries (currently via API; UI pending)
- Verified research centre acknowledgement, status updates, and responses

## 4. Mandatory Safeguards
1. Synthetic data only for demonstrations, onboarding, and QA.
2. Explicit, purpose-specific consent before any real personal data processing.
3. Written institutional and ethics committee (IEC/IRB) approvals prior to patient recruitment.
4. Human clinical investigator oversight of every eligibility decision.
5. Clear, persistent disclaimers that TrialBridge is informational only and not a medical device or diagnosis tool.
6. Documented incident reporting and rapid suspension workflow (`POST /api/v1/admin/institutions/{id}/suspend`).
7. Data retention and account deletion request handling.
