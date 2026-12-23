# TrialBridge — Final Threat Model (Phase 14)

**Last Updated:** 2026-12-23

## 1. Key Assets
- User credentials & active sessions (`user_accounts`, `auth_sessions`)
- Patient medical profiles & sourced facts (`patient_profiles`, `patient_facts`)
- Consent records & researcher access grants (`consent_records`, `researcher_patient_grants`)
- Patient-to-centre enquiries & messages (`patient_enquiries`, `enquiry_messages`)
- Institution verification state & site availability (`institutions`, `institution_sites`)
- Authoritative clinical trial registry data (`trials`, `trial_locations`)
- Signing/encryption secrets (`AUTH_JWT_SECRET`, `FIELD_ENCRYPTION_KEY`, `ADMIN_API_KEY`, `PATIENT_DATA_API_KEY`)

## 2. Trust Boundaries
1. **Browser / Public Client → Caddy Proxy (TLS)**: Untrusted network; enforces HTTPS, HSTS, security headers.
2. **Public API vs Authenticated API**: Public endpoints serve only normalized registry data; patient/enquiry/institution endpoints require JWT or scoped API key.
3. **Patient → Institution Boundary**: Patients only access their own records; verified institutions only access enquiries assigned to their `institution_id`.
4. **Admin → Platform Boundary**: Admin endpoints require `ADMIN` role or `X-Admin-API-Key`.
5. **Backend → External Registries**: Only official ClinicalTrials.gov API v2 is queried; CTRI/WHO ICTRP are non-operational placeholders.

## 3. Threats & Mitigations

| Threat | Mitigation | Residual Risk |
|---|---|---|
| Credential stuffing / brute force | Argon2id + account lockout (5 failures / 15 min) + auth rate limit | Medium (in-memory limiter is per-process) |
| Cross-patient IDOR | `can_access_patient_profile()` + Phase 14 ownership check in `create_enquiry()` | Low (tested in `test_security_auth.py`, `test_phase14_validation.py`) |
| Suspended/unverified institution data access | Phase 14 `_ensure_verified()` enforced across all staff enquiry routes | Low |
| CSRF on cookie-auth endpoints | Double-submit `tb_csrf` cookie + `X-CSRF-Token` header + SameSite=Lax | Low |
| False clinical eligibility impression | Three-state outcome (`MATCH`, `DOES_NOT_MATCH`, `UNKNOWN`); missing data stays `UNKNOWN`; disclaimers required | Medium (rule extraction covers 50% of QA cases; human investigator review mandatory) |
| Supply-chain dependency vulns | `npm audit` / `pip-audit` tracked in CI | High (open `next`/`zod`/dev-dep advisories noted in `SECURITY_ASSESSMENT.md`) |
| Secret leakage in logs/repo | `SensitiveDataFilter`, `.gitignore`, `_validate_production_secrets()` | Low |
| Registry poisoning / scraping violation | Provenance fields preserved; no CTRI scraping or CAPTCHA bypass | Low |
