# TrialBridge System Architecture

## Component Overview (Phase 01 + Phase 02 + Phase 03 + Phase 04 + Phase 05)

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
        BM25["BM25 Keyword Index<br/>(in-process, derived)"]
        Search["Semantic Search Service<br/>(resolve hits to PostgreSQL)"]
        Hybrid["Hybrid Search Service<br/>(BM25 + semantic -> RRF)"]
        PatientSvc["Patient Profile Service<br/>(provenance-first)"]
        CriteriaSvc["Eligibility Criteria Extractor<br/>(rule-based, deterministic)"]
        LLM["Optional LLM Interpretation<br/>(disabled by default)"]
        Eval["Criterion Evaluation Engine<br/>(MATCH / DOES_NOT_MATCH / UNKNOWN)"]
        Match["Eligibility Matching Service<br/>(discover -> extract -> evaluate)"]
        Repos["SQLAlchemy Repositories"]
        Routes["REST API<br/>(/health, /api/v1/*)<br/>incl. /admin/sync/*,<br/>/admin/semantic/*,<br/>/admin/hybrid/*,<br/>/patients/*, /matches/*"]
    end

    PG[("PostgreSQL 16 (source of truth)<br/>trials, trial_locations, trial_sources,<br/>trial_status_history, trial_change_history,<br/>trial_site_verification, registry_sources,<br/>registry_sync_runs, registry_sync_errors,<br/>trial_index_records, semantic_index_runs,<br/>patient_profiles, patient_medical_facts,<br/>trial_eligibility_criteria, eligibility_evaluations,<br/>eligibility_criterion_results, eligibility_evidence")]
    Chroma[("ChromaDB<br/>(derived, rebuildable vector index)")]
    Keyword[("In-process BM25 index<br/>(derived, rebuildable)")]

    Web["apps/web<br/>(Next.js + TS + Tailwind - Planned)"]
    AI["Optional LLM provider<br/>(openai-compatible)"]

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
    Repos --> BM25
    BM25 --> Keyword
    Routes --> Search
    Search --> Chroma
    Search --> Repos
    Routes --> Hybrid
    Hybrid --> BM25
    Hybrid --> Search
    Hybrid --> Repos
    SyncSvc -. "on_trial_changed (optional)" .-> Index
    Web -. "Planned" .-> Routes
    Routes --> PatientSvc
    Routes --> Match
    Routes --> CriteriaSvc
    PatientSvc --> Repos
    Match --> Hybrid
    Match --> CriteriaSvc
    Match --> Eval
    Match --> Repos
    CriteriaSvc -. "optional, disabled by default" .-> LLM
    CriteriaSvc --> Repos
    LLM -. "structured interpretation only" .-> AI
    Eval --> Repos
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

## Hybrid Search Architecture (Phase 04)

Hybrid retrieval combines a **keyword (BM25)** channel and the **semantic
(vector)** channel into a single, explainable ranked list. Both channels retrieve
independently and each returns a rank-ordered list of **stable trial ids**; the
lists are then fused with **Reciprocal Rank Fusion (RRF)**. Raw BM25 scores and
vector cosine similarities are **never** compared directly — only ranks enter the
fusion, because the two score scales are not commensurable.

PostgreSQL remains the single source of truth. The BM25 index is a **derived,
in-process, rebuildable** structure, exactly like the vector index: it is built
from the authoritative trials and can be discarded and rebuilt at any time.

```mermaid
sequenceDiagram
    participant Client
    participant API as GET /api/v1/search/hybrid
    participant Hybrid as Hybrid Search Service
    participant BM25 as BM25 Keyword Service
    participant Sem as Semantic Search Service
    participant DB as PostgreSQL

    Client->>API: q, limit, country, city, phase, recruitment_status, condition
    API->>Hybrid: search(query, limit, filters)
    par keyword channel
        Hybrid->>BM25: search(query, filters)
        BM25->>DB: (build index from trials if empty)
        BM25-->>Hybrid: trial ids + raw BM25 scores (ranked)
    and semantic channel
        Hybrid->>Sem: search(query, filters)
        Sem-->>Hybrid: trials + cosine similarity (ranked)
    end
    Hybrid->>Hybrid: convert scores -> ranks; RRF(d) = Σ w_i / (k + rank_i(d))
    Hybrid->>Hybrid: dedupe by trial id; apply optional ranking signals
    Hybrid->>DB: resolve/attach authoritative trials
    Hybrid->>Hybrid: apply relevance-aware filters; sort by final score
    Hybrid-->>API: ranked results + per-result ranking explanation
    API-->>Client: results + component_status + partial flag + ranking_notice
```

### BM25 keyword channel

`app/integrations/bm25/` implements the standard **Okapi BM25** ranking function
in dependency-free pure Python (mirroring the role of the `rank_bm25` library,
which is not a runtime dependency so CI never needs a download):

```
score(q, d) = Σ_t idf(t) · (tf(t, d)·(k1 + 1)) / (tf(t, d) + k1·(1 - b + b·|d|/avgdl))
idf(t)      = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
```

- `k1` (`BM25_K1`, default 1.5) controls term-frequency saturation; `b`
  (`BM25_B`, default 0.75) controls document-length normalisation.
- Documents are the **same three variants** used by semantic indexing
  (`OVERVIEW`, `CONDITIONS_INTERVENTIONS`, `ELIGIBILITY`) so both channels share
  provenance; ids are stable (`"{trial_id}::{variant}"`) making indexing
  idempotent and duplicate-free.
- `app/integrations/bm25/tokenizer.py` lowercases, splits on non-alphanumerics,
  keeps numeric tokens (e.g. `type 2`, `phase 3`) and appends a **small curated**
  set of clinical abbreviations (e.g. `t2dm` → `type 2 diabetes mellitus`). This
  is a retrieval heuristic applied symmetrically to documents and queries — **not
  a medical ontology** and it carries no clinical meaning.
- `BM25IndexService` (`app/services/bm25_index_service.py`) rebuilds/incrementally
  refreshes the index from PostgreSQL and removes stale per-trial variant
  documents when a variant's content disappears.

### Reciprocal Rank Fusion

```
RRF(d) = Σ_i  weight_i / (k + rank_i(d))
```

- `k` is configurable (`HYBRID_RRF_K`, default 60).
- `weight_i` are the per-channel weights (`HYBRID_BM25_WEIGHT`,
  `HYBRID_SEMANTIC_WEIGHT`, both default 1.0); setting a weight to 0 effectively
  mutes a channel without disabling it.
- `rank_i(d)` is the 1-based position of trial `d` in channel `i`.
- Trials that appear in **only one** list still receive that list's RRF
  contribution; the other term is simply omitted.
- Results are **deduplicated by stable trial id**. The original BM25 rank/score
  and semantic rank/similarity are preserved on every result for debugging.

### Ranking signals

An optional, fully configurable set of **relevance signals** refines the ordering:

```
final_score = rrf_score · (1 + Σ_j weight_j · signal_j)
```

| Signal | Default weight | Behaviour |
| --- | --- | --- |
| `condition` | 0.4 | 1.0 for an exact/phrase medical-condition match, else query-token overlap |
| `title` | 0.3 | Fraction of query tokens present in the trial title |
| `intervention` | 0.2 | Fraction of query tokens present in the trial interventions |
| `recruitment_status` | 0.0 | Registry-status priority (recruiting > enrolling-by-invitation > …) |
| `geography` | 0.2 | Fraction of the trial's sites matching an explicit `country`/`city` request |
| `freshness` | 0.1 | Internal data-freshness value (FRESH > NEEDS_REVALIDATION > STALE) |

`HYBRID_SIGNALS_ENABLED=false` disables all signals (pure RRF ordering). These
signals describe **retrieval relevance only** — never clinical suitability. In
particular the `recruitment_status` signal **defaults to weight 0**: a trial is
never promoted simply because its registry record says *recruiting*, because
registry status never confirms hospital-level site availability.

### Relevance-aware filters

Filters (`recruitment_status`, `country`, `city`, `phase`, `condition`) are
requested from both channels where the backend supports it and are then applied
**authoritatively and retriever-independently** against the resolved PostgreSQL
record. A trial is only ever excluded by a filter that was actually requested, so
a filter unsupported by one backend can never silently discard a relevant record.

### Graceful degradation

A failure in one channel never makes the whole search unavailable:

- If a channel raises, it is marked `failed` and the other channel's results are
  returned; the response is flagged `partial` with `component_status` per channel.
- If a channel is disabled by configuration, it is marked `disabled`.
- Diagnostics (`/api/v1/admin/hybrid/diagnostics`) report per-channel result
  counts, duplicates removed, per-component latency, the effective ranking
  configuration, failed components, and any notes (e.g. retrieved trials that no
  longer exist in PostgreSQL).

## Patient Eligibility Intelligence (Phase 05)

Phase 05 is a **criterion-level, explainable comparison engine**. It compares a
**structured patient profile** against the **published inclusion/exclusion
criteria** of relevant trials and returns three-state outcomes. Trial discovery
reuses the Phase 04 hybrid engine as the *first stage* so not every stored trial
is evaluated on every request.

> **Information support only.** The engine does **not** diagnose, does **not**
> decide clinical eligibility, and does **not** compute an eligibility
> probability. It never labels a patient *eligible* / *ineligible*. Every result
> is a *potential match based only on the information provided* and must be
> confirmed by authorised clinical investigators. Development, tests and fixtures
> use **synthetic profiles only**.

### Matching pipeline

```mermaid
sequenceDiagram
    participant Client
    participant API as POST /api/v1/patients/{id}/match
    participant Match as Eligibility Matching Service
    participant Hybrid as Hybrid Search Service (Phase 04)
    participant Criteria as Criteria Extractor
    participant Eval as Evaluation Engine
    participant DB as PostgreSQL

    Client->>API: query + filters (optional)
    API->>Match: match(patient_id, query, limit, filters)
    Match->>DB: load patient profile + facts (authoritative)
    Match->>Hybrid: search(query/filters) — relevant-trial discovery
    Hybrid-->>Match: ranked candidate trials (NOT every trial)
    loop each candidate trial
        Match->>Criteria: extract(trial) (cache/refresh)
        Criteria-->>Match: structured criteria (original text retained)
        Match->>Eval: evaluate(criterion, patient_context)
        Eval-->>Match: MATCH / DOES_NOT_MATCH / UNKNOWN + evidence
    end
    Match->>DB: persist evaluation + criterion results + evidence (versioned)
    Match-->>API: explainable matches + missing information
    API-->>Client: results + match_notice (no eligibility label/probability)
```

### Patient profile model

The profile is deliberately **sparse and provenance-first**; every medical fact
carries an explicit source and the time it was recorded, and **missing means
unknown, never absent**.

| Field (profile) | Notes |
| --- | --- |
| `age_years` / `date_of_birth` | Either may be supplied; age is derived when only DOB is present |
| `sex` | Stored, but only used where a criterion explicitly requires it |
| `country` / `city` / `region` | Geographic location for geographic criteria/filters |
| `source` | `SYNTHETIC` by default; profiles are synthetic during development |
| `profile_version` | Incremented on change; evaluations record the version used |

| Field (`patient_medical_facts`) | Notes |
| --- | --- |
| `fact_type` | CONDITION · SYMPTOM · TREATMENT · MEDICATION · MEDICAL_HISTORY · LABORATORY · PROCEDURE |
| `code` / `display` | Normalised code and as-recorded display text |
| `status` | ACTIVE · HISTORICAL · RESOLVED · UNKNOWN |
| `value_numeric` / `value_text` / `unit` / `unit_normalized` | Measurement value + unit |
| `onset_date` / `duration_days` / `measured_at` | Temporal context |
| `source` (required) / `source_detail` | Provenance |
| `confidence` | CERTAIN · PROBABLE · UNCERTAIN · UNKNOWN |
| `recorded_at` / `fact_hash` | When recorded and a per-profile content hash for de-duplication |

### Eligibility criteria extraction

`app/services/criteria_extraction.py` converts registry free-text into structured
criteria deterministically. Each `ExtractedCriterion` retains the **original
text** and records: `criterion_id`, `classification`, `category`, `operator`,
`value_min`/`value_max`/`value_text`, `unit`, `entities`, `temporal_condition`,
`confidence`, `extraction_method`, `requires_review`, `evidence_ref`, and the
`extraction_version`. Criteria the rules cannot confidently structure are
**preserved and marked `requires_review`** (evaluating to `UNKNOWN`) rather than
force-fit. Registry-published structured age/sex fields are captured as
`INC-AGE-REG` / `INC-SEX-REG`.

### Three-state evaluation

`app/services/eligibility_evaluator.py` is the single deterministic evaluation
point. `build_patient_context` assembles the patient facts once; `evaluate_criterion`
dispatches per category and always returns one of:

- `MATCH` — available, sufficiently reliable information satisfies the criterion.
- `DOES_NOT_MATCH` — available, sufficiently reliable information contradicts it.
- `UNKNOWN` — information is missing, ambiguous, outdated, or insufficient.

Safety invariants (fail-closed):

1. `UNKNOWN` is **never** coerced into a match.
2. Incompatible/unrecognised units yield `UNKNOWN` — values are only compared after
   unit normalisation/validation (`app/services/units.py`).
3. A diagnosis is **never** inferred from symptoms or labs; medications/diagnoses
   are **never** assumed from incomplete information.
4. Only facts with sufficient reliability (`CERTAIN`/`PROBABLE`) and non-outdated
   measurements participate; otherwise the outcome is `UNKNOWN`.
5. Exclusion criteria use **inverted polarity**: a satisfied exclusion predicate is
   a `DOES_NOT_MATCH`.

### Optional AI interpretation layer

For criteria the deterministic rules cannot confidently structure, an **optional**
LLM layer (`app/services/eligibility_llm.py`) may propose a structured
interpretation. It is **disabled by default** and fully configurable
(`ELIGIBILITY_LLM_ENABLED`, `ELIGIBILITY_LLM_PROVIDER`, model/key/base-url/timeout).
Control and safety properties:

- Output is validated with **Pydantic** (`LLMCriterionInterpretation`,
  `extra="forbid"`); malformed or unsupported responses raise `LLMResponseError`
  and are **rejected** (never applied).
- The schema contains **no patient-fact fields**, so the model cannot assert or
  invent patient facts; it only labels a criterion's structure.
- The model receives the original criterion plus only the **minimum** required
  context and is required to identify evidence and missing information.
- The original criterion is always retained for auditing.
- The LLM **never declares clinical eligibility**; it only proposes a structure
  that the deterministic evaluator then applies. Uncertain criteria remain
  `UNKNOWN` / require human review.

### Explainability & evidence

Every evaluation persists:

- `eligibility_evaluations` — trial + patient references, retrieval context,
  `evaluation_version`, `patient_profile_version`, inclusion/exclusion totals,
  outcome counts, summary, `evaluated_at`.
- `eligibility_criterion_results` — one row per criterion (classification,
  category, **original text**, outcome, method, explanation, comparison).
- `eligibility_evidence` — the supporting patient facts and/or missing-information
  records, with source and recorded time.

Re-running a match after the profile changes creates a **new evaluation**; the
prior rows are retained, so history is preserved and auditable.

### Clinical safety wording

Summaries use non-committal phrasing — *"Potential match based on the information
provided."*, *"Additional information is required."*, *"One or more criteria appear
inconsistent with the provided information."* No percentage is presented as a
probability of eligibility, and no eligible/ineligible label is produced.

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

    PATIENT_PROFILES ||--o{ PATIENT_MEDICAL_FACTS : "records"
    PATIENT_PROFILES ||--o{ ELIGIBILITY_EVALUATIONS : "evaluated via"
    TRIALS ||--o{ TRIAL_ELIGIBILITY_CRITERIA : "parsed into"
    TRIALS ||--o{ ELIGIBILITY_EVALUATIONS : "evaluated against"
    TRIAL_ELIGIBILITY_CRITERIA ||--o{ ELIGIBILITY_CRITERION_RESULTS : "instantiated as"
    ELIGIBILITY_EVALUATIONS ||--o{ ELIGIBILITY_CRITERION_RESULTS : "contains"
    ELIGIBILITY_CRITERION_RESULTS ||--o{ ELIGIBILITY_EVIDENCE : "supported by"
    PATIENT_MEDICAL_FACTS ||--o{ ELIGIBILITY_EVIDENCE : "cited as"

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
    PATIENT_PROFILES {
        string id PK
        string external_ref
        string display_label
        int age_years
        date date_of_birth
        string sex
        string country
        string city
        string source
        int profile_version
        datetime created_at
        datetime updated_at
    }
    PATIENT_MEDICAL_FACTS {
        string id PK
        string patient_profile_id FK
        string fact_type
        string code
        string status
        float value_numeric
        string value_text
        string unit
        string unit_normalized
        datetime measured_at
        string source
        string confidence
        datetime recorded_at
        string fact_hash UK
    }
    TRIAL_ELIGIBILITY_CRITERIA {
        string id PK
        string trial_id FK
        string registry_source
        string registry_id
        string criterion_id
        string classification
        string category
        text original_text
        string operator
        float value_min
        float value_max
        string unit
        float confidence
        string extraction_method
        bool requires_review
        string extraction_version
        datetime extracted_at
    }
    ELIGIBILITY_EVALUATIONS {
        string id PK
        string patient_profile_id FK
        string trial_id FK
        string registry_id
        string evaluation_version
        int patient_profile_version
        int total_inclusion
        int total_exclusion
        int match_count
        int does_not_match_count
        int unknown_count
        string status
        text summary_message
        datetime evaluated_at
    }
    ELIGIBILITY_CRITERION_RESULTS {
        string id PK
        string evaluation_id FK
        string trial_eligibility_criterion_id FK
        string criterion_id
        string classification
        string category
        text original_text
        string outcome
        string method
        text explanation
        jsonb comparison
        datetime evaluated_at
    }
    ELIGIBILITY_EVIDENCE {
        string id PK
        string criterion_result_id FK
        string patient_medical_fact_id FK
        string evidence_type
        text description
        string source
        datetime recorded_at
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
10. **Hybrid ranking is retrieval relevance only:** fused hybrid scores order
    results by how well they match the query; they are **not** a medical
    suitability score, a diagnosis, or a treatment recommendation, and must never
    be presented or used as a clinical eligibility decision.
11. **Registry status is not site availability:** a registry `RECRUITING` status
    never confirms that any hospital site has an open slot. Hybrid ranking
    therefore does **not** promote a trial on registry status by default (the
    status signal weight is 0), and hospital-level availability remains
    `UNVERIFIED` unless confirmed by an authorised source.
12. **Single-channel failures degrade gracefully:** the hybrid response is marked
    `partial` and reports the failed component rather than failing the whole
    search, and a filter unsupported by one retrieval backend never silently
    discards a potentially relevant record.
13. **Missing information is never a match:** a criterion with missing, ambiguous,
    outdated, or insufficient patient information evaluates to `UNKNOWN` — never
    `MATCH`. Omitted patient fields mean *unknown*, never *absent*, and the engine
    never assumes a patient lacks a condition that was not recorded.
14. **Evidence and provenance are mandatory:** every stored criterion keeps its
    **original registry text**; every evaluation stores criterion-level results
    with the supporting patient evidence (source + recorded time). Nothing is
    inferred without a citable fact.
15. **No unit mixing:** numeric comparisons require compatible, normalised units.
    Incompatible or unrecognised units produce `UNKNOWN`, never a coerced guess.
16. **No medical inference:** a diagnosis is never derived from symptoms or
    laboratory results, and medications/diagnoses are never assumed from partial
    data.

## Geolocation & Research Centre Discovery (Phase 07)

### Architecture

- **Data model (`0005_site_geolocation`):** Extends `trial_locations` with normalized address fields (`research_centre_name`, `address`, `postal_code`), coordinates (`latitude`, `longitude`, `geocoding_source`, `geocoded_at`), registry metadata (`registry_source`, `source_url`, `last_registry_update`), verification metadata (`verification_status`, `verification_method`, `verification_source`, `last_verification_at`), and a normalized deduplication key. Adds `geocode_cache` for persistent address-to-coordinate caching.
- **Site normalization (`app/services/site_normalization.py`):** Produces canonical address strings and deduplication keys so repeated syncs update existing sites rather than duplicating them.
- **Geocoding service (`app/services/geocoding_service.py`):** Modular, provider-configurable service that caches successful lookups, respects rate limits, handles incomplete/invalid addresses gracefully, records source & timestamp, and never invents coordinates.
- **Distance utilities (`app/services/geo.py`):** Implements the Haversine formula (WGS84 mean radius `6371.0088 km`), strict coordinate bounds checking (`lat ∈ [-90, 90]`, `lon ∈ [-180, 180]`), and radius clamping. All API distances are returned in kilometres.
- **Hybrid search integration (`app/services/hybrid_search_service.py`):** Adds optional `country`, `state`, `city`, `latitude`, `longitude`, and `radius_km` parameters. Geographic relevance is applied as a configurable signal alongside existing retrieval relevance without overriding clinical relevance or implying eligibility.
- **Frontend mapping (`apps/web/src/components/sites/`):** Uses Leaflet + `leaflet.markercluster` with dynamic client-only loading (`ssr: false`) and OpenStreetMap-compatible tiles with full attribution. Un-geocoded sites are preserved in list views and never plotted at guessed coordinates.

### Verification States

1. `UNVERIFIED` — Default when no authoritative source link is verified.
2. `REGISTRY_REPORTED` — Listed by a registry feed; does not confirm open slots.
3. `SOURCE_CONFIRMED` — Re-confirmed against an authoritative source post-ingestion.
4. `MANUALLY_VERIFIED` — Updated only by authorised operators (`X-Admin-API-Key`) with method, source, and timestamp recorded.
5. `STALE` — Prior verification is outdated and needs re-checking.

Trial-level `recruitment_status` is stored separately from both `registry_site_status` and `hospital_availability_status` (which defaults to `UNVERIFIED`).

### Privacy Principles

- Location sharing is strictly opt-in; no IP geolocation fallback is used.
- Device coordinates entered via browser geolocation are coarsened to ~1.1 km (`coarsenCoordinate`, 2 decimal places) and stored only client-side.
- Patient addresses are never geocoded unnecessarily, and precise coordinates are never persisted on the server.
17. **The LLM cannot decide and cannot fabricate:** the optional LLM layer is
    disabled by default, returns Pydantic-validated structured output (no
    patient-fact fields), rejects malformed responses, and only proposes a
    criterion *interpretation*. It never declares clinical eligibility, and the
    deterministic evaluator remains authoritative.
18. **No eligibility verdict or probability:** results are *potential matches
    based on the information provided*. TrialBridge never labels a patient
    eligible/ineligible and never presents a likelihood of eligibility; final
    determination rests with authorised clinical investigators.
