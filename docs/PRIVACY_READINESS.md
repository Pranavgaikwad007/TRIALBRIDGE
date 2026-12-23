# TrialBridge — Privacy Readiness (Phase 14)

**Assessment Date:** 2026-12-23

> **Important Disclaimer:** TrialBridge does **not** claim legal compliance with India's Digital Personal Data Protection Act, 2023 (DPDP Act), HIPAA, or GDPR. Formal compliance requires review by qualified Indian legal counsel, a Data Protection Officer, and relevant institutional/ethics bodies.

## 1. Alignment with DPDP Act 2023 Principles (Technical Readiness)

| Principle | Current Technical Implementation | Remaining Legal / Process Gap |
|---|---|---|
| Consent & Purpose Limitation | Registration captures explicit privacy policy, terms, and medical data processing consent. Independent consent purposes tracked in `consent_records`. Enquiries require explicit `consent_given=True` with scope and purpose. | Legal counsel must review notice text, language availability (including scheduled Indian languages where required), and verifiable consent workflows. |
| Withdrawal of Consent | `POST /api/v1/consent` allows withdrawal per purpose; withdrawing `MEDICAL_DATA_PROCESSING` or `RESEARCH_SHARING` immediately revokes active `ResearcherPatientGrant` rows. | Operational SOP required for notifying partner institutions to cease downstream processing after withdrawal. |
| Data Minimization | Enquiries reference `patient_profile_id` without duplicating patient contact details. Audit logs record identifiers/actions/outcomes, not medical prose or passwords. | Confirm retention windows for audit logs and withdrawn enquiries with legal counsel. |
| Right to Erasure / Deletion | `POST /api/v1/auth/account/deletion-requests` creates a tracked deletion request record with retention note. | Automated purge/anonymization worker and verification SLA are not yet automated. |
| Access Control & Security Safeguards | Argon2id, JWT + revocation, RBAC, IDOR checks (hardened in Phase 14), optional Fernet field encryption, TLS via Caddy. | Requires managed secrets, DB encryption at rest, access reviews, and incident breach-notification timeline aligned with DPDP rules in force. |
| Data Protection of Minors / Vulnerable Adults | Not implemented (no verifiable parental/guardian consent flow). | **Pilot must restrict participation to consenting adults only.** |

## 2. Pilot Data Rules

- Use **synthetic data** for all demonstrations, QA, and training.
- Do **not** process real patient medical records without written legal, institutional, ethics (IEC/IRB), privacy, and security approvals.
- Public APIs (`/api/v1/trials`, `/api/v1/search/*`, `/api/v1/sites/*`, `/api/v1/registries/status`) never expose patient profile or enquiry data.
