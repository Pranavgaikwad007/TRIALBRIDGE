# Enquiry Workflow

This document describes the lifecycle of a patient-to-research-centre enquiry.

---

## Status transitions

```
SUBMITTED
   │
   ├──► RECEIVED_BY_CENTRE
   │        │
   │        ├──► UNDER_REVIEW
   │        │        │
   │        │        └──► RESPONSE_SENT ──► CLOSED
   │        │
   │        └──► RESPONSE_SENT ──► CLOSED
   │
   ├──► REJECTED  (staff decision)
   │
   └──► PATIENT_WITHDREW  (patient action, from SUBMITTED | RECEIVED_BY_CENTRE | UNDER_REVIEW)
```

DRAFT is not currently used by the submission API (enquiries are submitted
directly) but is available as an internal state for future draft-save features.

---

## Step-by-step

### 1. Patient discovers a trial
The patient uses the trial search and matching features to find a relevant trial.

### 2. Patient selects a research centre
The patient browses participating research sites linked to that trial.

### 3. Patient reviews what will be shared
The patient sees a plain-language description of what information will be
shared with the research centre (`consent_scope`).

### 4. Patient consents and submits
`POST /api/v1/enquiries`
- `consent_given: true` is required.
- `consent_scope` and `consent_purpose` are recorded.
- Status: `SUBMITTED`.

### 5. Staff acknowledges receipt
`PATCH /api/v1/institutions/me/enquiries/{id}/status`
- `new_status: RECEIVED_BY_CENTRE`
- Recorded in `received_at` and status history.

### 6. Staff reviews
`new_status: UNDER_REVIEW` (optional intermediate step).

### 7. Staff responds
`POST /api/v1/institutions/me/enquiries/{id}/respond`
- Staff sends a message to the patient.
- Status automatically advances to `RESPONSE_SENT`.
- Patient sees the message via `GET /api/v1/enquiries/{id}/messages`.

### 8. Patient views response
`GET /api/v1/enquiries/{id}/messages` — only messages with `visible_to_patient: true`.
`GET /api/v1/enquiries/{id}/history` — full status timeline.

### 9. Enquiry is closed
Staff sets status to `CLOSED` when the interaction is complete.

### 10. Patient can withdraw at any withdrawable state
`POST /api/v1/enquiries/{id}/withdraw`
Withdrawable from: `SUBMITTED`, `RECEIVED_BY_CENTRE`, `UNDER_REVIEW`.

---

## Disclaimer

An enquiry is ONLY a request for contact. It does not imply:
- Clinical eligibility.
- Acceptance to the trial.
- A guaranteed participation slot.
- Enrolment in the trial.

This disclaimer is included in every enquiry API response.

---

## API endpoints

| Method | Path | Actor | Description |
|--------|------|-------|-------------|
| POST | `/enquiries` | Patient | Submit an enquiry |
| GET | `/patients/me/enquiries` | Patient | List own enquiries |
| GET | `/enquiries/{id}` | Patient or staff | Get enquiry detail |
| POST | `/enquiries/{id}/withdraw` | Patient | Withdraw an enquiry |
| GET | `/enquiries/{id}/messages` | Patient or staff | Get messages |
| GET | `/enquiries/{id}/history` | Patient or staff | Get status history |
| GET | `/institutions/me/enquiries` | Staff | List institution enquiries |
| PATCH | `/institutions/me/enquiries/{id}/status` | Staff | Update enquiry status |
| POST | `/institutions/me/enquiries/{id}/respond` | Staff | Send response message |
