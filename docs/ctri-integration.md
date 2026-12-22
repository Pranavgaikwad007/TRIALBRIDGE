# CTRI Integration Status & Access Requirements

**Registry:** Clinical Trials Registry – India (CTRI)
**Official Portal:** https://ctri.nic.in/ (mirrored at https://ctri.icmr.org.in/)
**Administered by:** ICMR – National Institute of Medical Statistics (NIMS)
**Current TrialBridge Status:** `PENDING_AUTHORIZED_ACCESS` (disabled)

## Access Methods Investigated (Phase 02)

The CTRI portal was reviewed for *officially available* automated access. Three
routes exist, and only the third is viable for TrialBridge today.

### 1. Public web search (`https://ctri.nic.in/Clinicaltrials/advsearch.php`)

- CTRI exposes a free public **web search** UI supporting keyword, condition,
  investigator, sponsor, and status filters.
- The search form is protected by a **CAPTCHA**. There is no documented
  machine-readable response format (HTML only).
- **TrialBridge will not bypass, solve, or automate around the CAPTCHA**, and will
  not perform unauthorised HTML scraping of `ctri.nic.in`.

### 2. Structured-data / bulk-data access

- CTRI does **not** publish a documented public REST API or an open bulk-download
  endpoint comparable to ClinicalTrials.gov API v2.
- Per-record structured exports and institutional data feeds are handled
  case-by-case by ICMR-NIMS; there is no self-service automated interface.

### 3. WHO ICTRP redistribution (authorised path)

- CTRI-registered studies are redistributed through the **WHO ICTRP** dataset
  (https://trialsearch.who.int/), refreshed **weekly** as CSV/XML bulk files, with
  an institutional SharePoint dataset available on request.
- This is the sanctioned route for machine-readable CTRI data and is why the
  TrialBridge `WHOICTRPConnector` exists. See
  [registry-capabilities.md](registry-capabilities.md).

### Possible official API arrangements

- A formal **ICMR-NIMS data request** for a periodic structured export or a
  documented API. Any such arrangement must be agreed in writing before the
  connector is enabled.

## Data-Use Restrictions

- TrialBridge uses **public clinical trial metadata only** and performs no
  CAPTCHA bypassing or unauthorised scraping.
- Attribution and provenance must be preserved (`registry_source = "ctri"`,
  `registry_id = "CTRI/YYYY/MM/NNNNNN"`, and a `source_url`).
- Refresh cadence, licensing, and field-mapping rules (especially recruitment
  status values and Indian hospital site identifiers) must be verified against any
  authorised dataset before writing the live adapter.

## Architectural Readiness

TrialBridge already defines a registry-agnostic adapter contract in
`apps/api/app/integrations/registries/base.py` (`BaseRegistryConnector`) and a
clearly documented **pending connector** in
`apps/api/app/integrations/registries/ctri.py` (`CTRIConnector`). It declares zero
capabilities and raises `RegistryIntegrationPendingError` for any operation.

The rest of the application keeps functioning without CTRI automation:

- A sync attempted against CTRI is recorded as an explanatory `FAILED`
  `registry_sync_runs` row (stage `integration`) instead of raising.
- `GET /api/v1/registries/status` and `GET /api/v1/admin/sync/status` report CTRI
  as `PENDING_AUTHORIZED_ACCESS` with the reason.

Once authorised structured-data access is secured, CTRI can be integrated by:

1. Implementing `search_studies()` and `get_study()` in `CTRIConnector` and
   flipping the relevant `RegistryCapabilities` flags.
2. Adding a dedicated `normalize_ctri_study()` function in
   `app/services/normalizer.py` (keeping `registry_source = "ctri"` and
   `registry_id = "CTRI/YYYY/MM/NNNNNN"`).
3. Enabling `ctri` in `registry_sources` and registering a normalizer route in
   `IngestionService`.

No changes to core database tables, repositories, or read API endpoints are
required.

## Next Steps to Investigate

1. Review ICMR-NIMS terms of use and contact CTRI regarding formal structured-data
   exports or API access.
2. Evaluate the WHO ICTRP authorised bulk dataset (weekly CSV/XML) as the
   near-term machine-readable source for CTRI-registered studies.
3. Verify attribution, licensing, refresh cadence, and field-mapping rules before
   writing the live adapter.
