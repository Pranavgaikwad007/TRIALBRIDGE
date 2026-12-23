# Patient Consent and Data Sharing

This document describes how TrialBridge handles patient consent in the context
of the clinical research network enquiry workflow.

---

## Principles

- Explicit, purpose-specific consent is required before any patient information
  is shared with a research centre.
- Consent is recorded with a timestamp, scope description, and purpose at the
  time of submission.
- Patients may withdraw their enquiry while it is in a withdrawable state.
- The minimum necessary information is shared; full medical records are never
  automatically transmitted.
- Patient contact information (email, phone) is never stored on the enquiry row.
  Only the patient's profile ID and user ID are referenced.

---

## Consent lifecycle

### At submission

1. The patient views exactly what information will be shared (consent_scope).
2. The patient explicitly checks a consent box (`consent_given: true`).
3. The consent timestamp, scope, and purpose are saved with the enquiry.
4. The enquiry cannot be submitted without `consent_given: true`.

### After submission

- The enquiry row retains the consent record for audit purposes.
- The patient may withdraw the enquiry via `POST /api/v1/enquiries/{id}/withdraw`
  while the enquiry is in `SUBMITTED`, `RECEIVED_BY_CENTRE`, or `UNDER_REVIEW` state.

### Withdrawal

When a patient withdraws:
- The enquiry status changes to `PATIENT_WITHDREW`.
- No further optional data sharing occurs.
- The enquiry record (including consent history and audit events) is retained
  for security, audit, and legal obligations.

---

## What is shared with the research centre

Staff at the research centre can see:

| Field | Shared |
|-------|--------|
| Patient profile ID | Yes (reference only, not PII) |
| Preferred contact method | Yes |
| Patient message | Yes (optional, patient-authored) |
| Consent scope description | Yes |
| Consent timestamp | Yes |
| Patient name | No |
| Patient email | No |
| Patient phone | No |
| Patient medical records | No |
| Full patient profile facts | No |

---

## Consent purposes

The enquiry workflow uses a dedicated consent purpose: `"Clinical trial enquiry"`.
This is distinct from the existing `ConsentPurpose` enum values used for
platform-wide consent (privacy policy, terms, medical data processing, research sharing).

---

## Important disclaimer

An enquiry does NOT mean:
- The patient is eligible for the trial.
- The patient has been accepted to the trial.
- A trial slot is guaranteed.
- The patient has enrolled in the trial.

This disclaimer is included in every enquiry API response.

---

## Limitations

- TrialBridge is NOT a medical device, diagnostic tool, or clinical eligibility authority.
- Deployments processing real patient information require an independent compliance
  assessment, lawful basis, and data-retention policy before use.
- Development and test environments must use synthetic patient profiles only.
