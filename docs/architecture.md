# TrialBridge System Architecture

## Phase 01 Component Overview

```mermaid
flowchart LR
    CTG["ClinicalTrials.gov API v2<br/>https://clinicaltrials.gov/api/v2"]
    CTRI["CTRI (Pending)<br/>https://ctri.nic.in/"]

    subgraph API["apps/api (FastAPI + Python 3.12+)"]
        Connectors["Registry Connectors<br/>(BaseRegistryConnector)"]
        Normalizer["Normalizer &<br/>Eligibility Parser"]
        Ingestion["Ingestion Service<br/>(Idempotent Upsert)"]
        Repos["SQLAlchemy Repositories"]
        Routes["REST API Endpoints<br/>(/health, /api/v1/*)"]
    end

    PG[("PostgreSQL 16<br/>(trials, trial_locations,<br/>trial_status_history,<br/>registry_sources,<br/>sync_runs, sync_failures)")]

    Web["apps/web<br/>(Next.js + TS + Tailwind - Planned)"]
    AI["Future Phase:<br/>ChromaDB + BM25 + RRF +<br/>LLM Eligibility Assessment"]

    CTG --> Connectors
    CTRI -. "Awaiting authorised access" .-> Connectors
    Connectors --> Normalizer --> Ingestion --> Repos --> PG
    Routes --> Repos
    Web -. "Planned" .-> Routes
    PG -. "Incremental content_hash diff" .-> AI
```

## Data Model Summary

```mermaid
erDiagram
    REGISTRY_SOURCES ||--o{ SYNC_RUNS : tracks
    SYNC_RUNS ||--o{ SYNC_FAILURES : logs
    SYNC_RUNS ||--o{ TRIAL_STATUS_HISTORY : triggers
    TRIALS ||--o{ TRIAL_LOCATIONS : has
    TRIALS ||--o{ TRIAL_STATUS_HISTORY : records

    TRIALS {
        string id PK
        string registry_source UK
        string registry_id UK
        string recruitment_status
        string content_hash
        jsonb raw_payload
        datetime last_fetched_at
    }
    TRIAL_LOCATIONS {
        string id PK
        string trial_id FK
        string facility_name
        string city
        string country
        string registry_site_status
        string hospital_availability_status
    }
    TRIAL_STATUS_HISTORY {
        string id PK
        string trial_id FK
        string previous_status
        string new_status
        datetime changed_at
    }
```

## Healthcare Data Integrity Rules

1. **Deduplication key:** `(registry_source, registry_id)` prevents duplicate records across repeated syncs.
2. **Change detection:** A deterministic SHA-256 `content_hash` over normalized substantive fields skips redundant writes and prevents unnecessary re-embedding in future semantic retrieval pipelines.
3. **Recruitment status fidelity:** Official statuses are preserved verbatim and mapped strictly. `ACTIVE_NOT_RECRUITING` is never treated as `RECRUITING`. Unrecognized statuses map to `UNKNOWN`.
4. **Hospital-level availability separation:** `trial_locations.registry_site_status` reflects what the registry reports; `trial_locations.hospital_availability_status` defaults strictly to `UNVERIFIED` and is preserved across routine registry syncs once confirmed by an authorised source.
5. **Source preservation:** Full original study JSON is stored in `trials.raw_payload`, alongside `registry_source`, `registry_id`, and `registry_url`.
6. **Partial dates:** Dates lacking day precision (e.g., `2023-05`) are preserved in `*_raw` columns without fabricating a day-of-month.
