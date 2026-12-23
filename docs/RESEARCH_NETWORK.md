# TrialBridge — Clinical Research Network

Phase 13 adds a consent-driven workflow connecting patients with verified
research institutions and their authorised staff.

---

## Architecture

```
patient (UserAccount, role=PATIENT)
    │
    ▼  POST /api/v1/enquiries
PatientEnquiry (consent stored with the enquiry row)
    │
    ├── institution_id ──► Institution (must be VERIFIED)
    └── site_id        ──► InstitutionSite (institution-managed)

InstitutionMembership
    ├── user_id ──► UserAccount (any role)
    ├── institution_id ──► Institution
    └── role: INSTITUTION_ADMIN | PRINCIPAL_INVESTIGATOR | RESEARCH_COORDINATOR | SITE_STAFF
```

### New database tables

| Table | Purpose |
|-------|---------|
| `institutions` | Registered research institutions; pending until admin-verified |
| `institution_verification_history` | Append-only record of every verification action |
| `institution_memberships` | Staff-to-institution membership with role and status |
| `institution_invitations` | Single-use SHA-256-hashed staff invitation tokens |
| `institution_sites` | Institution-managed site profiles linked to trial locations |
| `site_availability_history` | Append-only record of every availability change |
| `patient_enquiries` | Patient-to-centre enquiry records (no raw contact data) |
| `enquiry_messages` | Append-only message thread within an enquiry |
| `enquiry_status_history` | Append-only enquiry status transitions |

---

## Security model

- Institution registration always starts `PENDING_VERIFICATION`.
- Only `ADMIN` role users may set `VERIFIED`, `REJECTED`, or `SUSPENDED`.
- Staff access is scoped to their own institution via `InstitutionMembership`.
- Cross-institution access is blocked at the service layer by checking `institution_id`.
- Patient enquiry access is limited to the enquiry's `patient_user_id`.
- Site availability is NEVER inferred from registry recruitment status.
- Patient medical records are NEVER stored on or transmitted via an enquiry.
- All sensitive actions produce `AuditEvent` rows via `AuditService`.

---

## Permission matrix

| Action | PATIENT | INSTITUTION ADMIN | PI / RC / STAFF | ADMIN |
|--------|---------|------------------|-----------------|-------|
| Register institution | ✓ | ✓ | ✗ | ✓ |
| Verify / reject / suspend institution | ✗ | ✗ | ✗ | ✓ |
| Invite staff | ✗ | ✓ (own inst.) | ✗ | ✗ |
| Accept invitation | ✓ | ✓ | ✓ | ✓ |
| Update staff role / revoke | ✗ | ✓ (own inst.) | ✗ | ✗ |
| Create / update site | ✗ | ✓ | ✓ (own inst.) | ✗ |
| Update site availability | ✗ | ✓ | ✓ (own inst.) | ✗ |
| Submit enquiry | ✓ | ✗ | ✗ | ✗ |
| Withdraw enquiry | ✓ (own) | ✗ | ✗ | ✗ |
| View own enquiries | ✓ | ✗ | ✗ | ✗ |
| View institution enquiries | ✗ | ✓ (own inst.) | ✓ (own inst.) | ✗ |
| Update enquiry status | ✗ | ✓ (own inst.) | ✓ (own inst.) | ✗ |
| Respond to enquiry | ✗ | ✓ (own inst.) | ✓ (own inst.) | ✗ |
| List all institutions | ✗ | ✗ | ✗ | ✓ |

---

## Important limitations

- An enquiry is **not** an eligibility decision, acceptance, or enrolment guarantee.
  Every enquiry response includes a disclaimer communicating this clearly.
- Site availability is NEVER auto-derived from registry status.
  `UNVERIFIED` is the default for every new site.
- Invitation tokens are returned once to the inviting user; they should be
  delivered by email. The raw token is never stored — only its SHA-256 hash is persisted.
- The in-memory rate limiter applies per-worker; a Redis-backed limiter is
  recommended for multi-worker deployments.
