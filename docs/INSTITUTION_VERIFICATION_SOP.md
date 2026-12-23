# Institution Verification — Standard Operating Procedure

This document defines the process for verifying, rejecting, or suspending
research institutions on the TrialBridge platform.

---

## Principles

- Registration never automatically grants verified status.
- Only authorised TrialBridge administrators may approve or reject institutions.
- Every decision is recorded with the reviewer's user ID, timestamp, and optional note.
- Verification does not constitute accreditation. TrialBridge makes no regulatory claim.

---

## Verification states

| Status | Meaning |
|--------|---------|
| `PENDING_VERIFICATION` | Registered; awaiting admin review |
| `VERIFIED` | Approved; institution can access research features |
| `REJECTED` | Application not approved; reason recorded in note |
| `SUSPENDED` | Previously verified but access revoked; reason recorded |

Suspended and rejected institutions cannot create sites, invite staff, or receive enquiries.

---

## Workflow

### 1. Registration

1. Institution representative creates a user account.
2. They call `POST /api/v1/institutions` with required fields.
3. Status is set to `PENDING_VERIFICATION` automatically.
4. The representative is added as `INSTITUTION_ADMIN` member.
5. Admin staff are notified (via monitoring/log alert or future notification service).

### 2. Admin review

1. Admin lists pending institutions: `GET /api/v1/admin/institutions?verification_status=PENDING_VERIFICATION`
2. Admin reviews the registration details and any submitted documentation references.
3. Admin either:
   - Approves: `POST /api/v1/admin/institutions/{id}/verify` (with optional note)
   - Rejects: `POST /api/v1/admin/institutions/{id}/reject` (with reason in note)

### 3. After verification

- Status transitions to `VERIFIED`.
- Verification history is recorded.
- Institution staff can now create sites, invite staff, and receive enquiries.

### 4. Suspension

If a verified institution is found to have violated platform terms or misrepresented
information, an admin may suspend it:

`POST /api/v1/admin/institutions/{id}/suspend` (with reason)

This immediately prevents the institution from accessing restricted features.

---

## What verification means

TrialBridge verification confirms that the institution has successfully completed
the registration process and been approved by a platform administrator. It does **not**:

- Constitute regulatory accreditation
- Confirm GCP compliance
- Confirm ethics committee approval
- Guarantee the institution's current operational status

Patients must be informed that verification is a platform-level administrative
check, not a clinical endorsement.

---

## Review criteria (suggested, not exhaustive)

- Institution name matches a verifiable public entity
- Contact email domain matches the institution's official domain
- Website is reachable and consistent with the registration
- Registration or accreditation numbers are plausible (where provided)

---

## Audit

Every verification action creates:
1. An `InstitutionVerificationHistory` row (database)
2. An `AuditEvent` with `action=institution.{verified|rejected|suspended}`

These records are immutable and cannot be deleted through normal application flows.
