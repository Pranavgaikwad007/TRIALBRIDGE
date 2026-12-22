# TrialBridge System Architecture

## Component Overview (Phase 01 + Phase 02 + Phase 03)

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
        Docs["Trial Document Builder<br/>(overview / conditions / eligibility)"]
        Embed["Embedding Engine<br/>(configurable provider)"]
        Index["Semantic Index Service<br/>(content-hash idempotent)"]
        Search["Semantic Search Service<br/>(resolve hits to PostgreSQL)"]
        Repos["SQLAlchemy Repositories"]
        Routes["REST API<br/>(/health, /api/v1/*)<br/>incl. /admin/sync/* & /admin/semantic/*"]
    end

    PG[("PostgreSQL 16 (source of truth)<br/>trials, trial_locations, trial_sources,<br/>trial_status_history, trial_change_history,<br/>trial_site_verification, registry_sources,<br/>registry_sync_runs, registry_sync_errors,<br/>trial_index_records, semantic_index_runs")]
    Chroma[("ChromaDB<br/>(derived, rebuildable vector index)")]

    Web["apps/web<br/>(Next.js + TS + Tailwind - Planned)"]
    AI["Future Phase:<br/>BM25 + Reciprocal Rank Fusion +<br/>LLM Eligibility Assessment"]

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
    Repos --> Docs --> Embed --> Index
    Index --> Chroma
    Index --> Repos
    Routes --> Search
    Search --> Chroma
    Search --> Repos
    SyncSvc -. "on_trial_changed (optional)" .-> Index
    Web -. "Planned" .-> Routes
    Chroma -. "Similarity-ranked candidates" .-> AI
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

## Semantic Search Architecture (Phase 03)

Semantic retrieval is a **derived index over the authoritative data**. PostgreSQL
remains the source of truth; the vector store can be deleted and rebuilt entirely
from PostgreSQL at any time without data loss.

```mermaid
sequenceDiagram
    participant Sync as Sync Service / Admin / CLI
    participant Index as Semantic Index Service
    participant Doc as Trial Document Builder
    participant Emb as Embedding Engine
    participant Vec as Vector Store (ChromaDB / memory)
    participant DB as PostgreSQL

    Note over Sync,DB: Indexing (idempotent, content-hash based)
    Sync->>Index: run_index(trials? | all, rebuild?, prune?)
    Index->>DB: read trials (authoritative)
    Index->>Doc: build_documents(trial)
    Doc-->>Index: OVERVIEW / CONDITIONS_INTERVENTIONS / ELIGIBILITY (+ content_hash, metadata)
    Index->>DB: compare content_hash with stored trial_index_records
    alt document unchanged
        Index->>Index: skip (no embedding generated)
    else new or changed
        Index->>Emb: encode(document.text)
        Emb-->>Index: vector
        Index->>Vec: upsert(id="{trial_id}::{variant}", vector, metadata)
        Index->>DB: upsert trial_index_records (status=INDEXED)
    end
    opt full scan with prune
        Index->>Vec: delete ids not present in current document set
        Index->>DB: delete corresponding stale records
    end
    Index->>DB: record semantic_index_runs (counts, status)
```

```mermaid
sequenceDiagram
    participant Client
    participant API as GET /api/v1/search/semantic
    participant Search as Semantic Search Service
    participant Emb as Embedding Engine
    participant Vec as Vector Store
    participant DB as PostgreSQL

    Client->>API: q, limit, filters
    API->>Search: search(query, limit, filters)
    Search->>Emb: encode(query)
    Emb-->>Search: query vector
    Search->>Vec: query(vector, limit = limit * multiplier, where=metadata)
    Vec-->>Search: candidate hits (+ scores, metadata)
    Search->>Search: multi-value post-filters (country / condition / phase)
    Search->>DB: resolve surviving trial ids (authoritative records)
    DB-->>Search: trials (missing ids skipped)
    Search-->>API: hits (trial + similarity score), best score per trial
    API-->>Client: structured results + similarity_notice
```

Layers:

- **Trial document builder** (`app/services/trial_document_service.py`) maps a
  normalized trial to up to three `DocumentVariant` documents, each with a stable
  id (`"{trial_id}::{variant}"`), a SHA-256 content hash, and scalar provenance
  metadata. Empty variants are skipped.
- **Embedding engine** (`app/services/embedding_service.py`) is provider-agnostic
  (`auto` / `sentence_transformers` / `deterministic`) and exposes a serialisable
  `EmbeddingModelInfo` (provider, model name, version, dimension). The baseline
  model is **not medically validated**.
- **Vector store** (`app/integrations/vector_store/`) implements a minimal
  contract (`upsert` / `query` / `delete` / `list_ids` / `reset`) with a ChromaDB
  backend and an in-process fallback. It stores **scalar metadata only**.
- **Semantic index service** (`app/services/semantic_index_service.py`) performs
  content-hash idempotent upserts, records per-document outcomes in
  `trial_index_records`, records each run in `semantic_index_runs`, and prunes
  stale vectors on full scans. A model change auto-rebuilds **only** on a full
  scan, so an incremental pass never wipes other trials' vectors.
- **Retrieval service** (`app/services/semantic_search_service.py`) embeds the
  query, over-fetches candidates, applies post-filters, collapses hits per trial
  (best score wins), and resolves survivors against PostgreSQL. Hits for missing
  trials are skipped.

### Modular sync ↔ index integration

Registry synchronization and vector indexing are intentionally decoupled. The
ingestion service exposes an optional `on_trial_changed` hook (invoked after a
trial is inserted or updated); the sync service passes a collector when
`SEMANTIC_INDEX_ON_SYNC=true` and then runs indexing via
`index_trials_after_sync`. Any embedding or vector-store failure is logged and
recorded per document and **never** aborts ingestion or corrupts registry data.
Indexing is therefore fully recoverable and can be re-run at any time.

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
    TRIALS ||--o{ TRIAL_INDEX_RECORDS : "indexed as"
    SEMANTIC_INDEX_RUNS ||--o{ TRIAL_INDEX_RECORDS : "audits"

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
    TRIAL_INDEX_RECORDS {
        string id PK
        string trial_id FK
        string document_id UK
        string document_variant
        string content_hash
        string embedding_provider
        string embedding_model
        string embedding_model_version
        int embedding_dimension
        string status
        datetime indexed_at
        string index_run_id
    }
    SEMANTIC_INDEX_RUNS {
        string id PK
        string trigger
        string status
        string embedding_provider
        string embedding_model
        string embedding_model_version
        int embedding_dimension
        int total_trials
        int total_documents
        int indexed_count
        int skipped_count
        int failed_count
        int stale_removed_count
        datetime started_at
        datetime completed_at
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
8. **PostgreSQL is the source of truth for retrieval:** the vector store is a
   derived, rebuildable index. Semantic hits are always resolved back to the
   authoritative `trials` row, and hits for records that no longer exist are
   silently skipped — never surfaced.
9. **Similarity is a discovery signal, not a clinical decision:** semantic scores
   measure textual closeness only. They are never presented as (and must never be
   used to infer) clinical eligibility, diagnosis, treatment, or probability of
   enrolment success. The baseline embedding model is not medically validated.
