# Registry Capabilities

TrialBridge integrates with external clinical trial registries through a single
adapter contract, `BaseRegistryConnector`
(`apps/api/app/integrations/registries/base.py`). **Registries do not all support
the same operations**, so every adapter *declares* what it supports via a
`RegistryCapabilities` object and lists its gaps in `unsupported_operations`.

Nothing in the application assumes an operation is available: the sync
orchestrator checks `connector.capabilities.search_studies` before running, and a
registry without that capability produces an explanatory `FAILED` run rather than
an exception.

## Capability matrix

| Capability | ClinicalTrials.gov | CTRI | WHO ICTRP |
| --- | --- | --- | --- |
| `SEARCH_STUDIES` | ✅ API v2 `/studies` | ❌ pending authorised access | ❌ no public REST API |
| `FETCH_STUDY` | ✅ `/studies/{nctId}` | ❌ | ❌ |
| `SERVER_SIDE_STATUS_FILTER` | ✅ `filter.overallStatus` | ❌ | ❌ |
| `INCREMENTAL_BY_UPDATE_DATE` | ✅ `AREA[LastUpdatePostDate]RANGE[...]` | ❌ | ⚠️ weekly bulk refresh only |
| `SORT_BY_UPDATE_DATE` | ✅ `sort=LastUpdatePostDate:desc` | ❌ | ❌ |
| `BULK_EXPORT` | ✅ large extracts via date-range splitting | ❌ (via WHO ICTRP dataset) | ✅ weekly CSV/XML |
| `CROSS_REGISTRY_LINKING` | ❌ (TrialBridge-side only) | ❌ | ⚠️ record "bridging" in the portal |

Legend: ✅ supported · ⚠️ partial / indirect · ❌ not supported.

The live matrix is always available at runtime:

- `GET /api/v1/registries/status` (public, capability summary + counts)
- `GET /api/v1/admin/sync/status` (authenticated, includes `last_successful_sync_at`)

## ClinicalTrials.gov API v2

- **Docs:** https://clinicaltrials.gov/data-api/api · **Base:** `https://clinicaltrials.gov/api/v2`
- **Incremental sync:** `filter.advanced=AREA[LastUpdatePostDate]RANGE[YYYY-MM-DD,MAX]`
  combined with `sort=LastUpdatePostDate:desc`. Data refreshes on weekdays only.
- **Important limitation:** the API returns the *latest version* of each study and
  does **not** expose per-field change history. TrialBridge therefore computes
  field-level changes itself (see `docs/architecture.md` → Change Detection).
- **Pagination:** `pageToken`/`nextPageToken`; `pageSize` caps at 1000 and
  message-array responses cap at 10,000 studies, so large extracts are split by
  date range.

## Clinical Trials Registry – India (CTRI)

- **Portal:** https://ctri.nic.in/ (mirrored at https://ctri.icmr.org.in/),
  administered by ICMR – NIMS.
- **No documented public REST API.** Public web search exists but requires a
  CAPTCHA. TrialBridge does **not** bypass CAPTCHAs or scrape the portal.
- Status: `PENDING_AUTHORIZED_ACCESS`. See
  [ctri-integration.md](ctri-integration.md) for the full investigation.

## WHO ICTRP

- **Search portal:** https://trialsearch.who.int/ · **Platform:** https://www.who.int/tools/clinical-trials-registry-platform
- **Not a registry.** It aggregates datasets from primary registries (including
  ClinicalTrials.gov and CTRI) and refreshes them **weekly**.
- **Bulk data only:** CSV/XML export from the search portal; institutions may
  request a periodically refreshed SharePoint dataset via the ICTRP
  "Downloading records" page. No public REST API; portal crawling is not
  permitted.
- **Cross-registry linking** is provided by ICTRP *record bridging*, not an API.
- Status: `PENDING_AUTHORIZED_ACCESS`.

## Adding a new registry adapter

1. Create a connector class extending `BaseRegistryConnector` in
   `apps/api/app/integrations/registries/`, declaring `registry_code`,
   `display_name`, `base_url`, `integration_status`, `capabilities`,
   `unsupported_operations`, and `limitations`.
2. Register it in `_ADAPTER_CLASSES` in `registry.py`.
3. Add a `RegistryCode` enum member and a `registry_sources` row.
4. Add a `normalize_<registry>_study()` function in `app/services/normalizer.py`
   and route it in `IngestionService`.
5. Document any unsupported operations here and in the adapter docstring.
