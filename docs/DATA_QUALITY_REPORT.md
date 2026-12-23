# TrialBridge — Data Quality & Registry Reliability Report (Phase 14)

**Assessment Date:** 2026-12-23

## 1. Registry Integration Status

| Registry | Code | Status | Automated Access | Compliance Posture |
|---|---|---|---|---|
| ClinicalTrials.gov | `clinicaltrials_gov` | Operational (API v2) | Supported (`https://clinicaltrials.gov/api/v2`) | Public official REST API with retry/backoff and descriptive `User-Agent`. |
| CTRI (India) | `ctri` | `PENDING_AUTHORIZED_ACCESS` | Not available | No public REST API; CAPTCHA bypass and scraping are explicitly prohibited. Raises `RegistryIntegrationPendingError`. |
| WHO ICTRP | `who_ictrp` | `PENDING_AUTHORIZED_ACCESS` | Not available | Weekly CSV/XML bulk export or approved institutional dataset only; portal crawling is not performed. Raises `RegistryIntegrationPendingError`. |

## 2. Provenance & Data-Integrity Controls

Every normalized `Trial` record in PostgreSQL/SQLite preserves:
- `registry_id` (original registry identifier, e.g., `NCT...`)
- `registry_source` (unique with `registry_id` via `uq_trials_source_registry_id`)
- `registry_url` (authoritative source link)
- `registry_last_updated_date` and `registry_last_updated_raw`
- `last_fetched_at` (last check) vs `last_ingested_at` (last substantive content change)
- `raw_status` alongside normalized `recruitment_status`
- `content_hash` (idempotent change detection) and `raw_payload` (original source snapshot)

Every `TrialLocation` record preserves:
- `site_key` (unique per trial via `uq_trial_location_site_key` to prevent duplicate centre entries)
- `registry_site_status` (distinct from trial-level `recruitment_status`)
- `verification_status` (distinct from participant availability)
- `hospital_availability_status` (defaults to unverified; never inferred from registry recruitment status)

## 3. Edge Cases & Handling Verified by Tests

| Scenario | Handling Mechanism | Test Coverage |
|---|---|---|
| Duplicate trials | Unique constraint `(registry_source, registry_id)` + upsert | `test_ingestion_service.py`, `test_registry_matching.py` |
| Duplicate sites within a trial | Normalized `site_key` + unique constraint | `test_sites.py` |
| Missing / unknown statuses | Mapped to `RecruitmentStatus.UNKNOWN` with `raw_status` preserved | `test_status_mapping.py`, `test_normalizer.py` |
| Incremental sync boundary drift | Configurable overlap window (`CLINICALTRIALS_INCREMENTAL_OVERLAP_DAYS=1`) | `test_sync_service.py` |
| Failed sync runs / unreachable registry | Logged in `sync_runs` & error records without corrupting existing trials | `test_sync_service.py`, `test_admin_sync_endpoints.py` |
| Stale records | Threshold-based freshness classification (`30` fresh / `120` revalidation days) | `test_freshness_service.py` |
| Stale site verification | Configurable `SITE_VERIFICATION_STALE_DAYS=365` and `SITE_STALE_DAYS=90` | `test_sites.py`, `test_research_network.py` |
| Cross-registry duplicates | Registry identity matching service (`registry_matching.py`) | `test_registry_matching.py` |

## 4. Known Data Quality Limitations

1. **India coverage gap:** Until authorised CTRI/WHO ICTRP data feeds are onboarded, Indian trial coverage depends solely on ClinicalTrials.gov records that list Indian sites.
2. **No live registry SLA check in CI:** CI uses deterministic mock fixtures; live API schema changes require periodic staging smoke tests.
3. **Geocoding disabled by default:** Sites without registry-provided coordinates remain un-geocoded rather than inventing coordinates.
