# CTRI Integration Status & Access Requirements

**Registry:** Clinical Trials Registry – India (CTRI)  
**Official Portal:** https://ctri.nic.in/  
**Administered by:** ICMR – National Institute of Medical Statistics (NIMS)  
**Current TrialBridge Status:** `PENDING_AUTHORIZED_ACCESS` (disabled)

## Architectural Readiness

TrialBridge already defines a registry-agnostic adapter contract in
`apps/api/app/integrations/registries/base.py` (`BaseRegistryConnector`) and a
stub adapter in `apps/api/app/integrations/registries/ctri.py` (`CTRIConnector`).

Once authorised structured-data access is secured, CTRI can be integrated by:
1. Implementing `search_studies()` and `get_study()` in `CTRIConnector`.
2. Adding a dedicated `normalize_ctri_study()` function in `app/services/normalizer.py`
   (keeping `registry_source = "ctri"` and `registry_id = "CTRI/YYYY/MM/NNNNNN"`).
3. Enabling `ctri` in `registry_sources` and registering a normalizer route in `IngestionService`.

No changes to core database tables, repositories, or read API endpoints are required.

## Compliance & Technical Limitations

- **No confirmed public REST API:** Unlike ClinicalTrials.gov API v2, CTRI does not expose a documented public REST API suitable for automated ingestion in this phase.
- **No CAPTCHA bypassing:** TrialBridge will not bypass, solve, or automate around CAPTCHAs or bot-protection mechanisms.
- **No unauthorised scraping:** TrialBridge will not perform unauthorised HTML scraping of `ctri.nic.in`.

## Next Steps to Investigate

1. Review ICMR-NIMS terms of use and contact CTRI regarding formal structured-data exports or API access.
2. Evaluate WHO International Clinical Trials Registry Platform (ICTRP) authorised bulk data feeds, which include CTRI-registered studies under official distribution policies.
3. Verify attribution, licensing, refresh cadence, and field mapping rules (especially recruitment status values and Indian hospital site identifiers) before writing the live adapter.
