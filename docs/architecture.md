# TrialBridge System Architecture

## Component Overview (Phase 01 + Phase 02)

```mermaid
flowchart LR
    CTG["ClinicalTrials.gov API v2<br/>https://clinicaltrials.gov/api/v2"]
    CTRI["CTRI (Pending Authorised Access)<br/>https://ctri.nic.in/"]
    WHO["WHO ICTRP (Pending bulk dataset)<br/>https://trialsearch.who.int/"]

    subgraph API["apps/api (FastAPI + Python 3.12+)"]
        Connectors["Registry Adapters<br/>(BaseRegistryConnector + factory)"]
        Normalizer["Normalizer &<br/>Eligibility Parser"]
        Ingestion["Ingestion Service<br/>(Idempotent Upsert)"]
        Changes["Change Detection<br/>(field-level diff)"]
        Freshness["Freshness Service<br/>(internal classification)"]
        SyncSvc["Sync Service<br/>(watermark + retries + alerts)"]
        Sched["Sync Scheduler<br/>(APScheduler cron)"]
        Repos["SQLAlchemy Repositories"]
        Routes["REST API<br/>(/health, /api/v1/*)<br/>incl. protected /admin/sync/*"]
    end

    PG[("PostgreSQL 16<br/>trials, trial_locations, trial_sources,<br/>trial_status_history, trial_change_history,<br/>trial_site_verification, registry_sources,<br/>registry_sync_runs, registry_sync_errors")]

    Web["apps/web<br/>(Next.js + TS + Tailwind - Planned)"]
    AI["Future Phase:<br/>ChromaDB + BM25 + RRF +<br/>LLM Eligibility Assessment"]

    CTG --> Connectors
    CTRI -. "Awaiting authorised access" .-> Connectors
    WHO -. "Awaiting bulk dataset" .-> Connectors
    Connectors --> Normalizer --> Ingestion
    Ingestion --> Changes --> Repos
    Repos --> Freshness
    SyncSvc --> Ingestion
    Sched --> SyncSvc
    Repos --> PG
    Routes --> Repos
    Web -. "Planned" .-> Routes
    PG -. "Incremental change history" .-> AI
```

## Synchronization Architecture (Phase 02)

```mermaid
sequenceDiagram
    participant Trigger as Scheduler / Admin / CLI
    participant Sync as Sync Service
    participant Source as registry_sources (watermark)
    participant Adapter as Registry Adapter
    participant Ingest as Ingestion Service
    participant DB as PostgreSQL

    Trigger->>Sync: run_registry_sync(registry_code, trigger)
    Sync->>Adapter: check capabilities.search_studies
    alt no authorised interface (e.g. CTRI)
        Sync->>DB: record FAILED run (stage=integration)
    else supported
        Sync->>Source: read last_successful_sync_at
        Sync->>Sync: watermark = last_success - overlap_days
        loop attempt 0..retries (exp. backoff)
            Sync->>Adapter: search(updated_since, sort=LastUpdatePostDate:desc)
            Adapter-->>Sync: pages of raw studies
            Sync->>Ingest: normalize + diff + upsert
            Ingest->>DB: trial_sources / trials / history rows
            alt run FAILED and attempts remain
                Sync->>Sync: sleep(base * 2^attempt) then retry
            end
        end
        Sync->>Source: mark last_successful_sync_at on success
    end
    Sync->>Trigger: return SyncRun (auditable history)
    Sync->>Sync: send failure alert (webhook) if FAILED
```

Layers:

- **Registry adapters** (`app/integrations/registries/`) declare capabilities and
  implement search/fetch. A factory (`registry.py`) builds connectors and exposes
  metadata without instantiating HTTP clients.
- **Sync service** (`app/services/sync_service.py`) owns watermarks, run-level
  retries with exponential backoff, non-crashing handling of unsupported
  registries, failure alerts, and administrative read models. It is the single
  entry point for the scheduler, admin API, and CLI.
- **Ingestion service** (`app/services/ingestion_service.py`) fetches pages,
  normalizes records, detects changes, and performs idempotent upserts within one
  auditable `registry_sync_runs` row.

## Change Detection

The ClinicalTrials.gov API signals *that* a study changed (via
`LastUpdatePostDate`) but never reports *which* field changed. TrialBridge derives
this itself:

1. A deterministic SHA-256 `content_hash` over substantive normalized fields
   provides a fast "did anything change?" guard, so unchanged records are not
   reprocessed.
2. When the hash differs, `app/services/change_detection.py` builds a canonical
   snapshot of the tracked fields on both the stored trial and the incoming
   record and diffs them, producing per-field `added` / `updated` / `removed`
   entries.

Tracked fields: recruitment status · title · eligibility criteria · study
locations · hospital information · study phase · study dates · contact
information · registry last-updated date.

Each change is appended (immutably) to `trial_change_history`.

## Data Freshness (Phase 02)

Freshness is an **internal data-quality signal**, never a medical, recruitment, or
participant-availability status. It is computed only from timestamps that
genuinely exist on the record (`registry_last_updated_date` and the internal
`last_checked_at`); no timestamp is invented.

`app/services/freshness_service.py` classifying rules (in order):

| Condition | Classification |
| --- | --- |
| Source registry unreachable on the last attempt | `SOURCE_UNAVAILABLE` |
| Registry reports no last-updated date | `NEEDS_REVALIDATION` |
| Age ≤ `FRESHNESS_FRESH_DAYS` (default 30) | `FRESH` |
| Age ≤ `FRESHNESS_REVALIDATION_DAYS` (default 120) | `NEEDS_REVALIDATION` |
| Otherwise | `STALE` |

## Data Model Summary

```mermaid
erDiagram
    REGISTRY_SOURCES ||--o{ REGISTRY_SYNC_RUNS : "tracks"
    REGISTRY_SYNC_RUNS ||--o{ REGISTRY_SYNC_ERRORS : "logs"
    TRIALS ||--o{ TRIAL_LOCATIONS : "has"
    TRIALS ||--o{ TRIAL_SOURCES : "provenance"
    TRIALS ||--o{ TRIAL_STATUS_HISTORY : "records"
    TRIALS ||--o{ TRIAL_CHANGE_HISTORY : "records"
    TRIALS ||--o{ TRIAL_SITE_VERIFICATION : "verified at"
    TRIAL_LOCATIONS ||--o{ TRIAL_SITE_VERIFICATION : "site"

    TRIALS {
        string id PK
        string registry_source
        string registry_id
        string recruitment_status
        string raw_status
        string content_hash
        jsonb raw_payload
        date registry_last_updated_date
        datetime last_fetched_at
        datetime last_checked_at
        datetime last_ingested_at
        string source_url
    }
    TRIAL_SOURCES {
        string id PK
        string trial_id FK
        string registry_code
        string registry_id
        bool is_primary
        string source_url
        datetime first_seen_at
        datetime last_ingested_at
    }
    TRIAL_CHANGE_HISTORY {
        string id PK
        string trial_id FK
        string field_name
        string change_type
        jsonb previous_value
        jsonb new_value
        datetime detected_at
    }
    TRIAL_STATUS_HISTORY {
        string id PK
        string trial_id FK
        string previous_status
        string new_status
        datetime changed_at
    }
    REGISTRY_SYNC_RUNS {
        string id PK
        string registry_code FK
        string status
        string trigger
        int inserted_count
        int updated_count
        int unchanged_count
        int failed_count
        datetime started_at
        datetime completed_at
    }
    TRIAL_SITE_VERIFICATION {
        string id PK
        string trial_id FK
        string location_id FK
        string verification_status
        string verified_by
        datetime verified_at
    }
```

### Multi-registry provenance (no accidental merging)

The same trial can be registered in several registries (e.g. an NCT id and a CTRI
id). TrialBridge **never** merges unrelated studies automatically:

- Each `(registry_source, registry_id)` pair remains a distinct `trials` row.
- `trial_sources` records every registry a trial is known from. Repeated upserts
  of the same registry id reuse the same row and never duplicate the source.
- Explicit *linking* between two rows from different registries (with human
  confirmation) is the only way they are associated — no heuristic auto-merge.

## Scheduling

`app/services/sync_scheduler.py` runs an in-process APScheduler
`BackgroundScheduler`, started from the FastAPI lifespan when
`SYNC_SCHEDULER_ENABLED=true`. It registers one cron job per registry
(`SYNC_REGISTRY_SCHEDULES`) that calls the same `run_registry_sync` used by the
admin API and CLI. Jobs run with `max_instances=1` and `coalesce=True` to avoid
overlapping runs. Invalid cron expressions are logged and skipped. No broker or
external worker is required.

## Healthcare Data Integrity Rules

1. **Deduplication key:** `(registry_source, registry_id)` prevents duplicate
   records across repeated syncs.
2. **Change detection:** a SHA-256 `content_hash` plus field-level diffing skips
   redundant writes and produces an auditable per-field history.
3. **Recruitment status fidelity:** the original registry status is preserved in
   `raw_status` and the normalized status is stored separately. `ACTIVE_NOT_RECRUITING`
   is never treated as `RECRUITING`. Unrecognized statuses map to `UNKNOWN`.
4. **Hospital-level availability separation:** `trial_locations.registry_site_status`
   reflects what the registry reports; `trial_site_verification.verification_status`
   defaults strictly to `UNVERIFIED` and is only changed by an authorised source.
5. **Source preservation:** full original study JSON is stored in `trials.raw_payload`
   alongside `registry_source`, `registry_id`, and `source_url`.
6. **Partial dates:** dates lacking day precision (e.g. `2023-05`) are preserved in
   `*_raw` columns without fabricating a day-of-month.
7. **Failures never corrupt data:** every sync attempt is isolated in its own
   `registry_sync_runs` row; per-record failures are captured in
   `registry_sync_errors` and do not abort the run.
