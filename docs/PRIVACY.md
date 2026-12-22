# TrialBridge Privacy & Data Protection (Phase 08)

> **Not legal advice or a compliance certification.** Before serving real patients, TrialBridge requires a formal privacy impact assessment and legal review under applicable laws (e.g., India's DPDP Act, GDPR, HIPAA where relevant).

## Data Classification

| Category | Examples | Sensitivity | Handling |
| --- | --- | --- | --- |
| Public registry metadata | Trials, criteria text, site addresses | Low (public) | Stored normalized in PostgreSQL; attributed to source registry. |
| Account data | Email, display name, password hash, sessions | Personal | Password hashed with Argon2id; refresh tokens hashed with SHA-256. |
| Consent & audit records | Purpose, version, granted flag, audit events | Accountability | Append-only history; sensitive keys redacted automatically. |
| Patient profile & medical facts | Age, DOB, sex, conditions, labs, medications | **High (sensitive)** | Strict owner check; no medical values in logs or URLs; optional Fernet helper. |
| Coarse location preference | City/country text, ~1 km rounded browser coords | Moderate | Client-side opt-in only (`localStorage`); never inferred from server IP. |

## Consent Lifecycle

Four independent purposes (never bundled into one checkbox):

1. `PRIVACY_POLICY` — acknowledgement of account data handling.
2. `TERMS_OF_SERVICE` — informational-only disclaimer (not diagnosis/eligibility authority).
3. `MEDICAL_DATA_PROCESSING` — permission to compare profile facts against published criteria.
4. `RESEARCH_SHARING` — optional permission for explicitly authorized researchers.

Every grant or withdrawal appends a new row to `consent_records` with `purpose`, `version`, `granted`, `explanation`, and timestamp. Withdrawing `MEDICAL_DATA_PROCESSING` or `RESEARCH_SHARING` immediately revokes active `ResearcherPatientGrant` rows on the patient's profiles.

## Retention & Controlled Deletion

- Users may submit an account deletion request at `/app/account` (`POST /api/v1/auth/account/deletion-requests`).
- Requests enter a controlled `PENDING` workflow so records subject to legal or audit retention obligations are retained in de-identified form rather than indiscriminately erased.
- Audit logs and consent history should be governed by a formal retention schedule configured during production deployment.

## Logging & Minimization

- Application logs and audit contexts pass through `redact_sensitive_mapping()` to strip passwords, tokens, API keys, cookies, and authorization headers.
- Raw client IP addresses are not stored in `auth_sessions` or `audit_events`.
