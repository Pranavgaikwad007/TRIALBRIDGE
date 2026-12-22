# TrialBridge

**AI-Powered Clinical Trial Discovery and Patient Matching Platform**

TrialBridge helps patients discover relevant clinical trials across Indian and international registries by aggregating public registry records, normalizing eligibility criteria and site information, tracking recruitment status changes accurately, and linking back to official trial listings.

> **Safety Notice (Phase 01):** TrialBridge uses **public clinical trial metadata only**. It does **not** collect patient medical information, does **not** fabricate clinical trial records or recruitment statuses, and explicitly marks hospital-level participant availability as `UNVERIFIED` unless confirmed through an authorised source.

> **Safety Notice (Phase 05):** TrialBridge can compare a **structured patient profile** against published trial criteria and return **explainable, criterion-level potential matches**. It is a **discovery and information-support platform**, **not** a medical diagnosis tool, **not** a clinical eligibility authority, and **not** a medical device. It never labels a patient *eligible* or *ineligible*, never computes a probability of eligibility, and every result must be confirmed by authorised clinical investigators. Development, tests, and fixtures use **synthetic profiles only** — no real patient information. See [Privacy, security & clinical safety](#privacy-security--clinical-safety-phase-05).

> **Safety Notice (Phase 06):** TrialBridge's patient-facing web app **presents registry data** — it never fabricates trial records, recruitment statuses, coordinates or eligibility outcomes. A registry `RECRUITING` status is **not** proof that a hospital has an open place, and three-state results (`MATCH` / `DOES_NOT_MATCH` / `UNKNOWN`) are shown as-is with `UNKNOWN` **never** styled as success. Missing information is preserved as *unknown*, never as *absence*. See [Patient Experience (Phase 06)](#patient-experience-phase-06).


---

## Problem Statement

Finding relevant clinical trials is difficult for patients and caregivers:
- Trial records are fragmented across registries (e.g., ClinicalTrials.gov, CTRI).
- Eligibility criteria are buried in dense free-text blocks.
- Registry-level status is frequently confused with actual open slots at a specific hospital.
- Changes in recruitment status happen quietly without transparent history.

TrialBridge addresses this starting with a reliable, auditable, multi-registry ingestion foundation.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, HTTPX |
| **Database** | PostgreSQL 16 (with JSONB); SQLite compatibility for local tests |
| **Retrieval & AI (Phase 03 + 04 + 05)** | Hybrid retrieval: dependency-free Okapi BM25 keyword search + Sentence Transformers / ChromaDB semantic search, fused with Reciprocal Rank Fusion and configurable relevance signals. Phase 05 adds a deterministic, explainable patient-vs-criteria eligibility engine with an **optional, disabled-by-default** LLM interpretation layer (structured outputs validated with Pydantic) |
| **Frontend (Phase 06)** | Next.js 15 (App Router) · React 19 · TypeScript (strict), Tailwind CSS, TanStack Query v5, React Hook Form + Zod, Radix UI primitives, Vitest + Testing Library (`apps/web/ARCHITECTURE.md`) |
| **Infrastructure** | Docker, Docker Compose, Git & GitHub, environment-based configuration |

---

## Project Architecture

```mermaid
flowchart LR
    CTG["ClinicalTrials.gov API v2"]
    CTRI["CTRI (Pending Authorised Access)"]
    WHO["WHO ICTRP (Pending bulk dataset)"]

    subgraph API["apps/api (FastAPI)"]
        Conn["Registry Adapters"]
        Norm["Normalizer & Eligibility Parser"]
        Ing["Ingestion Service"]
        Changes["Change Detection"]
        Fresh["Freshness Service"]
        Sync["Sync Service + Scheduler"]
        DocPrep["Trial Document Builder<br/>(overview / conditions / eligibility)"]
        Embed["Embedding Engine<br/>(Sentence Transformers / deterministic)"]
        SemIndex["Semantic Index Service<br/>(content-hash idempotent)"]
        BM25Idx["BM25 Keyword Index<br/>(in-process, derived)"]
        SemSearch["Semantic Search Service"]
        Hybrid["Hybrid Search Service<br/>(BM25 + semantic -> RRF)"]
        Repo["SQLAlchemy Repositories"]
        REST["REST API (/health, /api/v1/*)"]
    end

    DB[("PostgreSQL 16")]
    Vectors[("ChromaDB<br/>(derived, rebuildable index)")]
    Keywords[("In-process BM25 index<br/>(derived, rebuildable)")]
    Web["apps/web (Next.js 15 UI)"]

    CTG --> Conn
    CTRI -. "Interface ready" .-> Conn
    WHO -. "Interface ready" .-> Conn
    Conn --> Norm --> Ing --> Changes --> Repo --> DB
    Sync --> Ing
    Repo --> Fresh
    REST --> Repo
    Repo --> DocPrep --> Embed --> SemIndex
    SemIndex --> Vectors
    SemIndex --> Repo
    Repo --> BM25Idx --> Keywords
    REST --> SemSearch
    SemSearch --> Vectors
    SemSearch --> Repo
    REST --> Hybrid
    Hybrid --> BM25Idx
    Hybrid --> SemSearch
    Sync -. "on_trial_changed (optional)" .-> SemIndex
    Web --> REST
```

### Monorepo Structure

```text
TRIALBRIDGE/
├── apps/
│   ├── api/
│   │   ├── alembic/              # Migrations (0001_initial_schema, 0002_sync_intelligence, 0003_semantic_index, 0004_patient_eligibility)
│   │   ├── app/
│   │   │   ├── api/v1/           # FastAPI routes (health, trials, registries, search,
│   │   │   │                     #   admin, admin/semantic, admin/hybrid, patients, matches)
│   │   │   ├── core/             # Settings, DB engine/session, logging, admin & patient-data security
│   │   │   ├── integrations/
│   │   │   │   ├── registries/   # Adapter contract, factory, ClinicalTrials.gov, CTRI, WHO ICTRP
│   │   │   │   ├── bm25/         # BM25 contract, tokenizer, in-process Okapi BM25 index
│   │   │   │   └── vector_store/ # Vector store contract, ChromaDB & in-memory backends
│   │   │   ├── models/           # SQLAlchemy ORM models & domain enums
│   │   │   ├── repositories/     # Persistence & query repositories
│   │   │   ├── schemas/          # Pydantic request/response & normalized schemas
│   │   │   ├── services/         # Normalizer, eligibility parser, change detection, freshness,
│   │   │   │                     #   ingestion, sync & scheduler, embedding, trial documents,
│   │   │   │                     #   semantic index & semantic search, BM25 index & hybrid search,
│   │   │   │                     #   patient profiles, criteria extraction, eligibility evaluator,
│   │   │   │                     #   optional LLM interpretation, eligibility matching
│   │   │   └── main.py           # FastAPI application entrypoint (starts scheduler)
│   │   ├── tests/                # Pytest suite with mocked HTTP transport & fixtures
│   │   ├── alembic.ini
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── requirements.txt
│   └── web/                      # Next.js 15 patient frontend (App Router)
│       ├── src/app/(public)/     # Landing, trial discovery list & [registryId] detail, about/how-it-works/privacy
│       ├── src/app/app/          # Patient workspace: dashboard, profile, medical, matches, saved, settings
│       ├── src/components/       # app/ common/ matching/ patient/ trials/ layout/ ui/
│       ├── src/lib/              # Typed API client, hooks, patient/trial helpers, session store
│       ├── src/types/api.ts      # Typed mirrors of FastAPI response schemas
│       ├── ARCHITECTURE.md       # Frontend architecture, data flow, safety rules
│       └── README.md             # Setup, scripts, routes, patient access
├── docs/
│   ├── architecture.md           # System, sync, semantic-search & ER diagrams
│   ├── registry-capabilities.md  # Registry capability matrix & gaps
│   └── ctri-integration.md       # CTRI compliance & access investigation notes
├── infrastructure/
│   └── docker-compose.yml        # PostgreSQL 16 + FastAPI stack
├── scripts/
│   ├── init_db.py                # Local schema initializer & registry seeder
│   ├── sync_clinicaltrials.py    # CLI sync runner
│   └── reindex_semantic.py       # CLI semantic (re-)indexing runner
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

---

## Prerequisites

- **Python 3.12+** (tested on Python 3.14)
- **PostgreSQL 16** (recommended for production/local dev) or **Docker Desktop**
- **Git**

---

## Local Installation

```bash
git clone https://github.com/Pranavgaikwad007/TRIALBRIDGE.git
cd TRIALBRIDGE

# Copy environment template and configure secrets locally (never commit .env)
cp .env.example .env

# Create and activate virtual environment for the API
cd apps/api
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# Linux / macOS
# source .venv/bin/activate

pip install -r requirements.txt
```

---

## Environment Variables

See [`.env.example`](.env.example) for the complete list:

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Environment mode (`development`, `staging`, `production`, `test`) |
| `DATABASE_URL` | `postgresql+psycopg://...` | SQLAlchemy database URL |
| `ADMIN_API_KEY` | *(required in prod)* | Secret header value (`X-Admin-API-Key`) protecting `/api/v1/admin/sync/*` |
| `ADMIN_ALLOW_DEV_OPEN` | `false` | Allows unauthenticated admin sync **only** when `APP_ENV=development` |
| `CLINICALTRIALS_API_BASE_URL` | `https://clinicaltrials.gov/api/v2` | ClinicalTrials.gov REST API v2 base URL |
| `CLINICALTRIALS_TIMEOUT_SECONDS` | `30.0` | HTTP request timeout |
| `CLINICALTRIALS_MAX_RETRIES` | `3` | Retry attempts for timeouts, HTTP 429, and transient 5xx responses |
| `CLINICALTRIALS_RETRY_BACKOFF_SECONDS` | `1.0` | Base exponential backoff delay |
| `CLINICALTRIALS_INCREMENTAL_OVERLAP_DAYS` | `1` | Safety overlap subtracted from the incremental watermark |
| `FRESHNESS_FRESH_DAYS` | `30` | Age (days) at or below which a record is `FRESH` |
| `FRESHNESS_REVALIDATION_DAYS` | `120` | Age (days) at or below which a record `NEEDS_REVALIDATION` |
| `SYNC_SCHEDULER_ENABLED` | `false` | Enables the background synchronization scheduler |
| `SYNC_SCHEDULER_TIMEZONE` | `UTC` | Timezone for cron schedules |
| `SYNC_REGISTRY_SCHEDULES` | `{"clinicaltrials_gov": "0 3 * * *"}` | Per-registry cron schedules (JSON or `registry=cron` pairs) |
| `SYNC_DEFAULT_MAX_STUDIES` | `200` | Default max studies per scheduled/admin run |
| `SYNC_DEFAULT_MAX_PAGES` | `10` | Default max API pages per run |
| `SYNC_DEFAULT_PAGE_SIZE` | `100` | Default page size for orchestrated runs |
| `SYNC_RETRY_ATTEMPTS` | `3` | Run-level retries on transient upstream failure |
| `SYNC_RETRY_BACKOFF_SECONDS` | `30.0` | Base delay for run-level exponential backoff |
| `SYNC_ALERT_WEBHOOK_URL` | *(none)* | Optional webhook receiving a JSON POST when a sync run fails |
| `SEMANTIC_SEARCH_ENABLED` | `true` | Master switch for `/api/v1/search/semantic` |
| `EMBEDDING_PROVIDER` | `auto` | `auto` · `sentence_transformers` · `deterministic` (see [Semantic Search](#semantic-search-phase-03)) |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | Configurable baseline embedding model (replaceable; **not medically validated**) |
| `EMBEDDING_MODEL_VERSION` | *(none)* | Optional pinned model revision recorded in the index |
| `EMBEDDING_DEVICE` | `cpu` | Torch device for the Sentence Transformers model |
| `EMBEDDING_BATCH_SIZE` | `32` | Embedding batch size |
| `EMBEDDING_NORMALIZE` | `true` | L2-normalise embeddings before storing |
| `EMBEDDING_CACHE_DIR` | *(none)* | Optional local cache directory for model weights |
| `EMBEDDING_TRUST_REMOTE_CODE` | `false` | Allow remote code for custom models (security-sensitive) |
| `DETERMINISTIC_EMBEDDING_DIMENSION` | `256` | Dimension of the offline deterministic fallback embedder |
| `VECTOR_STORE_PROVIDER` | `auto` | `auto` · `chroma` · `memory` |
| `CHROMA_PERSIST_DIRECTORY` | `./.chroma` | Persistent ChromaDB directory |
| `CHROMA_COLLECTION_NAME` | `trialbridge_trials` | ChromaDB collection name (cosine space) |
| `SEMANTIC_SEARCH_DEFAULT_LIMIT` | `10` | Default number of semantic results |
| `SEMANTIC_SEARCH_MAX_LIMIT` | `50` | Hard server-side cap on semantic results |
| `SEMANTIC_SEARCH_CANDIDATE_MULTIPLIER` | `4` | Candidate over-fetch factor before post-filtering |
| `SEMANTIC_INDEX_ON_SYNC` | `false` | Auto-(re)index trials changed by a registry sync |
| `SEMANTIC_REINDEX_BATCH_SIZE` | `100` | Batch size for full re-indexing |
| `HYBRID_SEARCH_ENABLED` | `true` | Master switch for `/api/v1/search/hybrid` |
| `BM25_ENABLED` | `true` | Enables the keyword (BM25) retrieval channel |
| `BM25_K1` | `1.5` | Okapi BM25 term-frequency saturation (`> 0`) |
| `BM25_B` | `0.75` | Okapi BM25 document-length normalisation (`0.0`–`1.0`) |
| `HYBRID_SEARCH_DEFAULT_LIMIT` | `10` | Default number of hybrid results |
| `HYBRID_SEARCH_MAX_LIMIT` | `50` | Hard server-side cap on hybrid results |
| `HYBRID_CANDIDATE_MULTIPLIER` | `4` | Candidate over-fetch factor applied per retriever |
| `HYBRID_RRF_K` | `60` | RRF smoothing constant `k` |
| `HYBRID_BM25_WEIGHT` | `1.0` | Keyword-channel weight in the RRF sum |
| `HYBRID_SEMANTIC_WEIGHT` | `1.0` | Semantic-channel weight in the RRF sum |
| `HYBRID_SIGNALS_ENABLED` | `true` | Enable optional relevance ranking signals |
| `HYBRID_SIGNAL_CONDITION_WEIGHT` | `0.4` | Weight for an exact/phrase condition match |
| `HYBRID_SIGNAL_TITLE_WEIGHT` | `0.3` | Weight for title relevance |
| `HYBRID_SIGNAL_INTERVENTION_WEIGHT` | `0.2` | Weight for intervention relevance |
| `HYBRID_SIGNAL_RECRUITMENT_STATUS_WEIGHT` | `0.0` | Registry-status signal (**off by default**; not a site-availability signal) |
| `HYBRID_SIGNAL_GEOGRAPHY_WEIGHT` | `0.2` | Weight for geographic relevance |
| `HYBRID_SIGNAL_FRESHNESS_WEIGHT` | `0.1` | Weight for registry data freshness |
| `MATCHING_ENABLED` | `true` | Master switch for the patient-matching endpoints (`/api/v1/patients/*`, `/api/v1/matches/*`) |
| `PATIENT_DATA_API_KEY` | *(required outside dev)* | Secret header value (`X-Patient-API-Key`) protecting patient-data endpoints. **Separate scope** from `ADMIN_API_KEY` (least privilege) |
| `PATIENT_ALLOW_DEV_OPEN` | `false` | Allows unauthenticated patient-data access **only** when `APP_ENV=development`; fails closed otherwise |
| `MATCHING_TRIAL_LIMIT` | `5` | Relevant trials (discovered via hybrid search) evaluated per match run |
| `MATCHING_MAX_TRIAL_LIMIT` | `20` | Server-side cap on the per-request trial limit |
| `ELIGIBILITY_EXTRACTION_ENABLED` | `true` | Master switch for structured eligibility-criteria extraction |
| `ELIGIBILITY_MIN_CONFIDENCE` | `0.5` | Minimum rule-based confidence for a criterion to be treated as structured (below → `requires review` → `UNKNOWN`) |
| `ELIGIBILITY_LLM_ENABLED` | `false` | Enables optional LLM-assisted criterion interpretation (off by default) |
| `ELIGIBILITY_LLM_PROVIDER` | `none` | LLM provider (`none` · `openai_compatible`) |
| `ELIGIBILITY_LLM_MODEL` | *(none)* | Model name for the LLM interpretation layer |
| `ELIGIBILITY_LLM_API_KEY` | *(none)* | API key for the configured LLM provider (keep in the environment, never in code) |
| `ELIGIBILITY_LLM_BASE_URL` | *(none)* | Base URL for an OpenAI-compatible endpoint |
| `ELIGIBILITY_LLM_TIMEOUT_SECONDS` | `30.0` | Per-call timeout for the LLM interpretation layer |
| `ELIGIBILITY_LLM_MAX_CRITERIA` | `20` | Hard cap on LLM interpretations per trial (prevents unbounded calls) |
| `PATIENT_PROFILE_MAX_FACTS` | `500` | Maximum medical facts accepted on a single patient profile |
| `CORS_ORIGINS` | `["http://localhost:3000",...]` | Allowed CORS origins (JSON array or comma-separated) |

---

## Database Setup & Migrations

With PostgreSQL running and `DATABASE_URL` set in `.env`:

```bash
cd apps/api
alembic upgrade head
```

For quick local SQLite experimentation without PostgreSQL:

```bash
# PowerShell
$env:DATABASE_URL="sqlite:///./trialbridge_local.db"
python ../../scripts/init_db.py
```

---

## Docker Setup

Start PostgreSQL 16 and the FastAPI service (automatically runs `alembic upgrade head` on startup):

```bash
docker compose -f infrastructure/docker-compose.yml up --build
```

The API will be available at `http://localhost:8000` with interactive OpenAPI docs at `http://localhost:8000/docs`.

---

## Running the API

```bash
cd apps/api
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## Running Data Synchronization

Phase 02 adds an **incremental, watermark-aware** synchronization layer
(`app/services/sync_service.py`) used by the scheduler, the admin API, and the
CLI. The same trial is updated in place (no duplicates) and every attempt is
recorded in `registry_sync_runs`.

### Incremental sync

For ClinicalTrials.gov the watermark is the registry's `last_successful_sync_at`
minus `CLINICALTRIALS_INCREMENTAL_OVERLAP_DAYS`, translated to
`filter.advanced=AREA[LastUpdatePostDate]RANGE[...]` with
`sort=LastUpdatePostDate:desc`. Only records the registry reports as changed are
re-fetched; unchanged records are skipped via the content hash.

### Option 1: CLI script

```bash
# From repo root (with venv activated)
python scripts/sync_clinicaltrials.py \
  --condition "breast cancer" \
  --country "India" \
  --status RECRUITING \
  --page-size 10 \
  --max-studies 20
```

### Option 2: Protected admin endpoints

```bash
# Adapter-driven, incremental run (recommended)
curl -X POST http://localhost:8000/api/v1/admin/sync/run \
  -H "Content-Type: application/json" \
  -H "X-Admin-API-Key: <your-admin-api-key>" \
  -d '{"registry_code": "clinicaltrials_gov", "incremental": true, "max_studies": 100}'

# Direct ClinicalTrials.gov filter run (Phase 01 route, retained)
curl -X POST http://localhost:8000/api/v1/admin/sync/clinicaltrials \
  -H "Content-Type: application/json" \
  -H "X-Admin-API-Key: <your-admin-api-key>" \
  -d '{"condition": "diabetes", "country": "India", "statuses": ["RECRUITING"], "page_size": 10, "max_studies": 20}'
```

### Background scheduling

Set `SYNC_SCHEDULER_ENABLED=true` to run the in-process scheduler. It registers
one cron job per entry in `SYNC_REGISTRY_SCHEDULES` (default: daily
ClinicalTrials.gov sync at 03:00 UTC). Invalid cron expressions are logged and
skipped; no broker or external worker is required.

```bash
# PowerShell example
$env:SYNC_SCHEDULER_ENABLED="true"
$env:SYNC_REGISTRY_SCHEDULES='{"clinicaltrials_gov": "0 3 * * *"}'
uvicorn app.main:app --port 8000
```

---

## Data Intelligence (Phase 02)

### Change detection

ClinicalTrials.gov reports *that* a study changed but not *which* field changed.
TrialBridge stores a SHA-256 `content_hash` and, when it differs, computes a
per-field diff (`app/services/change_detection.py`) across:
recruitment status · title · eligibility criteria · study locations · hospital
information · study phase · study dates · contact information · registry
last-updated date. Each detected change is appended to `trial_change_history`.
Unchanged records are never reprocessed.

### Recruitment status & history

The original registry status is preserved in `trials.raw_status` and the
normalized internal status is stored separately in `recruitment_status`. All nine
official statuses are distinguished (`RECRUITING`, `NOT_YET_RECRUITING`,
`ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`, `COMPLETED`, `SUSPENDED`,
`TERMINATED`, `WITHDRAWN`, `UNKNOWN`). `ACTIVE_NOT_RECRUITING` is never treated as
`RECRUITING`. Status transitions are appended to `trial_status_history`.

### Data freshness

Every trial exposes its registry last-updated date, internal last-checked and
last-ingested timestamps, data source, source URL, and a sync-health
classification. Freshness is an **internal data-quality signal** (not a medical or
recruitment status): `FRESH`, `NEEDS_REVALIDATION`, `STALE`, `SOURCE_UNAVAILABLE`.
It is derived only from timestamps that genuinely exist; no timestamp is invented.
See [docs/architecture.md](docs/architecture.md#data-freshness-phase-02).

### Registry adapters

A single contract (`BaseRegistryConnector`) with declared capabilities supports
ClinicalTrials.gov, CTRI, and WHO ICTRP. Registries do **not** share the same
capabilities — the matrix and unsupported operations are documented in
[docs/registry-capabilities.md](docs/registry-capabilities.md).

---

## Semantic Search (Phase 03)

Phase 03 adds **natural-language clinical trial retrieval**. A query is embedded
and matched against a vector index of the trials; the most similar trials are
resolved back to the authoritative PostgreSQL records.

> **Discovery signal only.** Similarity scores measure semantic closeness between
> the query text and indexed trial documents. They are **not** a clinical
> eligibility assessment and **not** a probability of enrolment success. Vector
> similarity is never used to infer eligibility.

### Architecture

1. **Document preparation** (`app/services/trial_document_service.py`) turns each
   normalized trial into up to **three semantically distinct documents** instead
   of one unstructured blob: `OVERVIEW` (title, summary, description, keywords,
   phase), `CONDITIONS_INTERVENTIONS` (diseases + treatments), and `ELIGIBILITY`
   (criteria + demographics). Each document carries provenance metadata
   (`trial_id`, `registry_source`, `registry_id`, `source_url`) and a SHA-256
   `content_hash` of its text. Empty variants are skipped so no meaningless
   vectors are stored.
2. **Embedding engine** (`app/services/embedding_service.py`) provides a
   configurable, replaceable embedder (`EMBEDDING_PROVIDER`). It records the
   provider, model name, model version, and dimension with every indexed run.
3. **Vector store** (`app/integrations/vector_store/`) stores embeddings with
   scalar metadata. Each vector is keyed by a stable document id
   (`"{trial_id}::{variant}"`) so re-indexing is an **idempotent upsert** and
   duplicates are impossible.
4. **Indexing service** (`app/services/semantic_index_service.py`) computes each
   document's content hash and only re-embeds documents whose searchable text
   actually changed. Full scans prune vectors that no longer correspond to any
   trial document. Every run is recorded in `semantic_index_runs`; per-document
   outcomes are recorded in `trial_index_records`.
5. **Retrieval service** (`app/services/semantic_search_service.py`) embeds the
   query, searches the vector store, collapses multiple document hits per trial
   (keeping the best score), and resolves the survivors against PostgreSQL.
   Hits whose trial no longer exists are skipped — the vector store is a derived
   index and **PostgreSQL remains the source of truth**.

### Embedding model configuration

The default baseline is `sentence-transformers/all-MiniLM-L6-v2`, a lightweight
general-purpose model intended for local development. It is **not medically
validated**. The architecture is deliberately model-agnostic so a biomedical or
multilingual model can be evaluated later by changing `EMBEDDING_MODEL_NAME`
(re-run with `rebuild=true` so all vectors are regenerated in the new space).

| `EMBEDDING_PROVIDER` | Behaviour |
| --- | --- |
| `auto` *(default)* | Use Sentence Transformers **if installed**, otherwise fall back to the offline deterministic embedder |
| `sentence_transformers` | Always use the real model; fail loudly (`EmbeddingUnavailableError`) if the dependency is missing |
| `deterministic` | Force the dependency-free feature-hashing embedder (offline/CI only; not a semantic model) |

`VECTOR_STORE_PROVIDER` mirrors this: `auto` uses ChromaDB when installed and
otherwise falls back to an in-process store; `chroma` requires it; `memory`
forces the non-persistent store.

### ChromaDB setup

ChromaDB is an **optional** dependency. Install it for real persistent retrieval:

```bash
cd apps/api
pip install "chromadb>=0.5,<2.0" "sentence-transformers>=3.0,<6.0"
```

With `VECTOR_STORE_PROVIDER=auto` (or `chroma`), vectors are persisted to
`CHROMA_PERSIST_DIRECTORY` (default `./.chroma`, already git-ignored) in the
`CHROMA_COLLECTION_NAME` collection using cosine space. No server is required —
a local `PersistentClient` is used. If ChromaDB (or Sentence Transformers) is not
installed, the API still starts and semantic search still works using the
in-memory / deterministic fallback.

### Indexing workflow

```bash
# 1) Ingest/refresh trials (Phase 02)
python scripts/sync_clinicaltrials.py --status RECRUITING --max-studies 50

# 2) Build the semantic index. Unchanged documents are skipped via content hashes.
python scripts/reindex_semantic.py

# Full rebuild (wipes stored vectors and re-embeds everything)
python scripts/reindex_semantic.py --rebuild

# Inspect index status
python scripts/reindex_semantic.py --status
```

Indexing is also available over the protected admin API (see below). To index
trials **automatically** as they change during a registry sync, set
`SEMANTIC_INDEX_ON_SYNC=true`. This is **off by default** so embeddings are never
generated as a side-effect of ingestion unless explicitly enabled. Indexing
failures are recorded per document and never abort or corrupt the registry sync.

### API usage examples

```bash
# Basic natural-language search
curl "http://localhost:8000/api/v1/search/semantic?q=type%202%20diabetes%20studies%20in%20India"

# With a result limit and metadata filters
curl "http://localhost:8000/api/v1/search/semantic?q=breast+cancer+immunotherapy&limit=5&status=RECRUITING&country=India&phase=PHASE3&condition=breast"
```

```jsonc
{
  "query": "type 2 diabetes studies in India",
  "limit": 10,
  "total": 1,
  "results": [
    {
      "trial_id": "…",
      "registry_source": "clinicaltrials_gov",
      "registry_id": "NCT…",
      "title": "…",
      "conditions": ["Type 2 Diabetes Mellitus"],
      "recruitment_status": "RECRUITING",
      "study_phase": "PHASE3",
      "locations": ["Mumbai, India"],
      "countries": ["India"],
      "similarity_score": 0.42,
      "source_url": "https://clinicaltrials.gov/study/NCT…",
      "registry_last_updated_date": "2026-12-01",
      "freshness": { "status": "FRESH", "…": "…" }
    }
  ],
  "applied_filters": { "country": "India" },
  "similarity_notice": "Similarity scores measure semantic closeness … NOT a clinical eligibility assessment …"
}
```

Metadata filters are supported at the vector-store level for
`recruitment_status` and post-retrieval for `country`, `phase`, and `condition`.

### Re-indexing instructions

- **Incremental (default):** `python scripts/reindex_semantic.py` re-embeds only
  documents whose content hash changed and (optionally) prunes stale vectors.
- **Full rebuild:** `python scripts/reindex_semantic.py --rebuild` — required
  after changing `EMBEDDING_MODEL_NAME`, `EMBEDDING_MODEL_VERSION`,
  `DETERMINISTIC_EMBEDDING_DIMENSION`, or when the vector store is corrupt.
- **Via API:** `POST /api/v1/admin/semantic/reindex` with
  `{"rebuild": true, "prune": true, "limit": 500}`.
- A full scan with a changed model auto-rebuilds; an incremental pass over a
  subset of trials never wipes vectors belonging to other trials.

### Known limitations

- The baseline embedding model is **general-purpose and not medically validated**;
  biomedical terminology may be represented imperfectly.
- Only `recruitment_status` is filtered inside the vector store; `country`,
  `phase`, and `condition` filters are applied after over-fetching candidates, so
  an over-aggressive filter can return fewer than `limit` results.
- ChromaDB and Sentence Transformers are optional; without them retrieval uses an
  in-process store and a deterministic (lexical, not semantic) embedder.
- Similarity reflects *textual* closeness only. It does not read eligibility
  criteria against a patient profile and must never be treated as a
  recommendation, diagnosis, or eligibility decision.

---

## Hybrid Search & Intelligent Ranking (Phase 04)

Phase 04 adds **hybrid clinical trial discovery**: a keyword (**BM25**) channel and
the Phase 03 **semantic (vector)** channel retrieve independently, and their
rank-ordered results are fused into a single, explainable ranked list using
**Reciprocal Rank Fusion (RRF)**. See
[docs/architecture.md](docs/architecture.md#hybrid-search-architecture-phase-04)
for the diagrams and formula details.

> **Retrieval relevance only.** Hybrid scores describe how well a trial matches the
> query. They are **not** a clinical eligibility assessment, a medical suitability
> score, a diagnosis, or a treatment recommendation, and a registry `RECRUITING`
> status **never** confirms that a hospital site has an open slot.

### Why hybrid?

Keyword and semantic retrieval fail in different ways: BM25 excels at exact
medical terms, acronyms and codes but misses paraphrases; semantic retrieval
captures meaning but can drift on rare terminology. Fusing both gives the recall of
one and the precision of the other.

### BM25 keyword retrieval

- Implemented as a **dependency-free, in-process Okapi BM25** index
  (`app/integrations/bm25/`) — no `rank_bm25` install and no model download, so CI
  stays offline and deterministic (mirroring the Phase 03 design).
- Indexes the **same document variants** as semantic search (`OVERVIEW`,
  `CONDITIONS_INTERVENTIONS`, `ELIGIBILITY`): titles, conditions, summaries,
  interventions, keywords and eligibility criteria.
- Tokenisation lowercases, splits on non-alphanumerics, keeps numeric tokens, and
  expands a **small curated** set of clinical abbreviations (e.g. `t2dm` →
  `type 2 diabetes mellitus`). This is a retrieval heuristic, **not a medical
  ontology**.
- Documents use **stable ids** (`"{trial_id}::{variant}"`), so (re)indexing is
  idempotent; and stale variant documents are removed when a variant's content
  disappears — no duplicate or obsolete records.
- Indexing is derived and rebuildable: **PostgreSQL remains the authoritative
  store**.

### Reciprocal Rank Fusion (RRF)

```
RRF(d) = Σ_i  weight_i / (k + rank_i(d))
```

- `k` is configurable (`HYBRID_RRF_K`, default 60).
- `weight_i` are per-channel weights (`HYBRID_BM25_WEIGHT`,
  `HYBRID_SEMANTIC_WEIGHT`), so either channel can be up- or down-weighted.
- `rank_i(d)` is the 1-based position of trial `d` in channel `i`.
- Trials found by only one channel still contribute; results are **deduplicated by
  stable trial id**.
- Raw BM25 and vector similarity scores are **never treated as comparable** — only
  ranks are fused. Original component ranks/scores are retained for debugging.

### Ranking signals

Optional, fully configurable **relevance signals** refine ordering
(`final_score = rrf_score · (1 + Σ weight_j · signal_j)`): exact condition match,
title relevance, intervention relevance, registry recruitment status, geographic
relevance, and registry data freshness. Weights are documented in
[`.env.example`](.env.example) and
[docs/architecture.md](docs/architecture.md#ranking-signals). The registry-status
signal **defaults to weight 0** so a trial is never promoted simply because its
registry says *recruiting*.

### API usage examples

```bash
# Basic hybrid search
curl "http://localhost:8000/api/v1/search/hybrid?q=type%202%20diabetes%20studies%20in%20India"

# With a limit and relevance-aware filters
curl "http://localhost:8000/api/v1/search/hybrid?q=breast+cancer+immunotherapy&limit=5&country=India&city=Mumbai&phase=PHASE3&recruitment_status=RECRUITING&condition=breast"
```

```jsonc
{
  "query": "type 2 diabetes studies in India",
  "limit": 10,
  "total": 1,
  "results": [
    {
      "trial_id": "…",
      "registry_source": "clinicaltrials_gov",
      "registry_id": "NCT…",
      "title": "…",
      "conditions": ["Type 2 Diabetes Mellitus"],
      "brief_summary": "…",
      "recruitment_status": "RECRUITING",
      "study_phase": "PHASE3",
      "locations": ["Mumbai, India"],
      "countries": ["India"],
      "source_url": "https://clinicaltrials.gov/study/NCT…",
      "registry_last_updated_date": "2026-12-01",
      "final_score": 0.0524,
      "rrf_score": 0.0328,
      "signal_boost": 0.6,
      "bm25_rank": 1,
      "bm25_score": 3.94,
      "semantic_rank": 2,
      "semantic_similarity": 0.42,
      "ranking_explanation": {
        "matched_by": ["bm25", "semantic"],
        "bm25_rank": 1,
        "semantic_rank": 2,
        "rrf_score": 0.0328,
        "signal_boost": 0.6,
        "signals": { "condition": 0.4, "title": 0.2 },
        "summary": "Matched by bm25 and semantic (keyword (BM25) rank 1, semantic rank 2); RRF 0.0328; ranking signals condition +0.4, title +0.2."
      },
      "freshness": { "status": "FRESH", "…": "…" }
    }
  ],
  "applied_filters": { "country": "India" },
  "partial": false,
  "component_status": { "bm25": "ok", "semantic": "ok" },
  "ranking_notice": "Hybrid ranking combines keyword (BM25) and semantic (vector) retrieval … NOT a clinical eligibility assessment …"
}
```

### Relevance-aware filters

`country`, `city`, `phase`, `recruitment_status`, and `condition` are requested
from both channels where supported and applied **authoritatively** against the
resolved PostgreSQL record. A trial is only excluded by a filter that was actually
requested, so a filter unavailable in one backend can never silently discard a
relevant record.

### Diagnostics & graceful degradation

Protected admin routes expose index health and a per-request breakdown
(per-channel result counts, duplicates removed, latency, ranking configuration,
failed components). If one channel fails or is disabled the search still returns
the other channel's results, flagged `partial`, rather than failing entirely.

### Re-indexing the keyword index

The keyword index is built automatically on first use and can be rebuilt explicitly:

```bash
# Rebuild the BM25 keyword index from PostgreSQL (protected admin route)
curl -X POST http://localhost:8000/api/v1/admin/hybrid/reindex \
  -H "Content-Type: application/json" \
  -H "X-Admin-API-Key: <your-admin-api-key>" \
  -d '{"limit": 500}'
```

### Known limitations

- BM25 is a purely lexical bag-of-words model: it does not understand synonyms
  beyond the small curated abbreviation map, and does not model word order.
- The in-process keyword index is **not shared across processes**. With multiple
  API workers each process builds its own index (it is cheap and rebuildable);
  a shared/persistent keyword index is a future enhancement.
- Ranking signals are **heuristic and configurable**, tuned by token overlap — they
  are a discovery aid, not a clinical judgement.
- Hybrid score magnitudes are meaningful only *relative to the current
  configuration*; changing `HYBRID_RRF_K` or the weights changes absolute scores.
  Compare ranks, not absolute values, across configurations.

---

## Patient Eligibility Intelligence (Phase 05)

Phase 05 turns TrialBridge from a **trial discovery** platform into a **patient
eligibility intelligence** platform: it compares a structured patient profile
against the published inclusion/exclusion criteria of relevant trials and returns
**explainable, criterion-by-criterion potential matches**. See
[docs/architecture.md](docs/architecture.md#patient-eligibility-intelligence-phase-05)
for the pipeline diagrams.

> **Information support only.** Phase 05 is **not** a diagnosis, **not** a
> clinical eligibility decision, and **not** a medical device. It never labels a
> patient *eligible* or *ineligible* and never computes a probability of
> eligibility. Every result must be confirmed by authorised clinical
> investigators. Development, tests and fixtures use **synthetic profiles only**.

### Patient profile structure

A profile (`patient_profiles`) is intentionally **sparse and provenance-first**.
It holds optional demographic anchors (age or date of birth, sex only where a
criterion requires it, geographic location) and a list of
`patient_medical_facts`, each of which is one of: medical condition, symptom,
prior treatment, current medication, medical history, laboratory measurement, or
procedure. Every fact carries:

- **`source`** (required) — where the fact came from (`PATIENT_REPORTED`,
  `CLINICIAN_RECORDED`, `LAB_SYSTEM`, `SYNTHETIC`, …) and optional `source_detail`.
- **`recorded_at`** and optional **`measured_at` / `onset_date` / `duration_days`** —
  when the fact was recorded and, for labs, when it was measured.
- **`status`** (`ACTIVE` / `HISTORICAL` / `RESOLVED` / `UNKNOWN`) and
  **`confidence`** (`CERTAIN` / `PROBABLE` / `UNCERTAIN` / `UNKNOWN`).
- Numeric or text value plus **unit** (normalised on write).

Design guarantees:

- **Missing information is a first-class state.** An omitted field means *unknown*,
  **never** *absent*. The engine does not assume a patient lacks a condition
  because it was not recorded.
- Facts are **de-duplicated** by a content hash per profile (`fact_hash`), so the
  same fact can be re-submitted without duplicating it.
- Frozen, verifiable identifiers and timestamps (`created_at` / `updated_at`,
  `profile_version`) support evaluation history.

### Eligibility criteria extraction

The registry's free-text inclusion/exclusion blocks are processed by a
**deterministic, rule-based extractor** (`app/services/criteria_extraction.py`)
into structured criteria (`trial_eligibility_criteria`). Each stored criterion
keeps:

- the **original registry text** (never discarded/overwritten),
- a normalised description, `category` (AGE, SEX, LABORATORY, CONDITION, …),
- `classification` (INCLUSION / EXCLUSION), `operator` (BETWEEN, `>`, `<`, …),
- `value_min` / `value_max` / `value_text` and `unit`,
- `entities`, `temporal_condition`, `confidence`, `extraction_method`,
- `requires_review` and an `evidence_ref`, plus an `extraction_version`.

If extraction is **uncertain**, the criterion is preserved verbatim and marked
`requires_review` rather than being forced into an incorrect structure. Structured
age/sex fields published directly by the registry are also captured
(`INC-AGE-REG` / `INC-SEX-REG`).

### Three-state evaluation (MATCH / DOES_NOT_MATCH / UNKNOWN)

The evaluation engine (`app/services/eligibility_evaluator.py`) compares patient
facts against individual criteria and returns exactly one of three outcomes:

| Outcome | Meaning |
| --- | --- |
| `MATCH` | Available, **sufficiently reliable** information *satisfies* the criterion |
| `DOES_NOT_MATCH` | Available, **sufficiently reliable** information *contradicts* the criterion |
| `UNKNOWN` | Information is **missing, ambiguous, outdated or insufficient** |

`UNKNOWN` is a deliberately safe outcome and is **never** treated as a match.
Deterministic evaluation covers age ranges, numeric laboratory thresholds (with
unit normalisation/validation), simple date ranges, explicit diagnosis
requirements, and clearly structured treatment-history requirements.

Safety rules enforced by the engine:

- **Incompatible units are never compared** (an unrecognised or mismatched unit
  yields `UNKNOWN`, not a guess).
- A diagnosis is **never** inferred from symptoms or laboratory results, and a
  medication/diagnosis is **never** assumed from incomplete information.
- Outdated measurements (beyond `DEFAULT_LAB_VALIDITY_DAYS`) and low-reliability
  facts degrade to `UNKNOWN`.
- Exclusion criteria are evaluated with **inverted polarity** (a satisfied
  exclusion predicate is a `DOES_NOT_MATCH`).

### AI-assisted criteria interpretation (optional)

Complex natural-language criteria that the rules cannot reliably structure may be
interpreted by an **optional LLM layer** (`app/services/eligibility_llm.py`),
**disabled by default** (`ELIGIBILITY_LLM_ENABLED=false`). When enabled:

- The provider is configurable (`ELIGIBILITY_LLM_PROVIDER`), and the original
  criterion is always retained for auditing.
- Responses are **structured outputs validated with Pydantic**
  (`LLMCriterionInterpretation`, `extra="forbid"`): malformed or
  unsupported responses are **rejected**, and there is no schema field that lets
  the model assert patient facts — the model **cannot invent patient facts**.
- The model is asked to cite evidence for its interpretation and to identify
  missing information, and it is given only the **minimum required** context.
- The LLM only proposes a *structured interpretation* of a criterion; it **never
  declares final clinical eligibility**. Deterministic evaluation remains
  authoritative, and criteria that stay uncertain remain `UNKNOWN` / require
  human review.

### Explainable matching results

For each patient/trial pair the matching service
(`app/services/eligibility_matching_service.py`) records an `eligibility_evaluations`
row plus one `eligibility_criterion_results` row per criterion and
`eligibility_evidence` rows for the supporting facts. A result contains:

- trial identifier + title, total inclusion/exclusion counts,
- the **MATCH / DOES_NOT_MATCH / UNKNOWN** counts,
- the criterion-by-criterion evaluation, each with the **original registry
  criterion**, explanation, comparison, method and supporting patient evidence,
- a transparent summary and an evaluation timestamp.

Wording follows a safe, non-committal vocabulary:

- "Potential match based on the information provided."
- "Additional information is required."
- "One or more criteria appear inconsistent with the provided information."

### Matching workflow

1. A synthetic/authorised patient profile is stored (`POST /api/v1/patients`).
2. `POST /api/v1/patients/{patient_id}/match` runs **relevant-trial discovery
   first** via the Phase 04 hybrid search engine (not every stored trial),
   honouring the request's optional query and filters.
3. Trials' criteria are extracted and evaluated; criterion-level outcomes and
   evidence are recorded.
4. Evidence-based explanations and the missing-information list are returned.
5. Re-running the match after the profile changes creates a **new evaluation
   version**, while history is preserved (`GET /api/v1/patients/{patient_id}/matches`).

### API usage examples

```bash
# 1) Create a synthetic patient profile (patient-data key required)
curl -X POST http://localhost:8000/api/v1/patients \
  -H "Content-Type: application/json" \
  -H "X-Patient-API-Key: <your-patient-data-key>" \
  -d '{
    "display_label": "Synthetic demo profile",
    "age_years": 54,
    "sex": "FEMALE",
    "country": "India",
    "city": "Mumbai",
    "facts": [
      {"fact_type": "CONDITION", "code": "type 2 diabetes mellitus",
       "status": "ACTIVE", "confidence": "CERTAIN", "source": "SYNTHETIC"},
      {"fact_type": "LABORATORY", "code": "hba1c", "value_numeric": 7.4, "unit": "%",
       "status": "ACTIVE", "confidence": "CERTAIN", "source": "SYNTHETIC",
       "measured_at": "2026-12-01T00:00:00Z"}
    ]
  }'

# 2) Run a match (relevant-trial discovery + criterion-level evaluation)
curl -X POST http://localhost:8000/api/v1/patients/<patient_id>/match \
  -H "Content-Type: application/json" \
  -H "X-Patient-API-Key: <your-patient-data-key>" \
  -d '{"query": "type 2 diabetes", "condition": "diabetes", "recruitment_status": "RECRUITING"}'

# 3) Read evaluation history and a single evaluation
curl "http://localhost:8000/api/v1/patients/<patient_id>/matches" \
  -H "X-Patient-API-Key: <your-patient-data-key>"
curl "http://localhost:8000/api/v1/matches/<evaluation_id>" \
  -H "X-Patient-API-Key: <your-patient-data-key>"
```

```jsonc
{
  "evaluation_id": "…",
  "patient_profile_id": "…",
  "trial_id": "…",
  "registry_id": "NCT…",
  "trial_title": "…",
  "total_inclusion": 6,
  "total_exclusion": 4,
  "match_count": 3,
  "does_not_match_count": 1,
  "unknown_count": 6,
  "summary_message": "Potential match based on the information provided. Additional information is required.",
  "criterion_results": [
    {
      "criterion_id": "INC-1",
      "classification": "INCLUSION",
      "category": "AGE",
      "original_text": "Participants must be between 18 and 65 years of age.",
      "outcome": "MATCH",
      "method": "DETERMINISTIC",
      "explanation": "Patient age 54 years satisfies the required age 18-65 years.",
      "evidence": [{"evidence_type": "PATIENT_FACT", "description": "Patient age 54 years (from profile)."}]
    }
  ],
  "missing_information": [{"criterion_id": "INC-4", "category": "LABORATORY", "description": "…"}],
  "evaluated_at": "2026-12-23T12:00:00Z",
  "match_notice": "This is an information-support result … NOT a clinical eligibility determination …"
}
```

### Privacy, security & clinical safety (Phase 05)

- **Synthetic data by default.** Development, tests, and fixtures use synthetic
  profiles only; no real patient information is used or required.
- **Least-privilege patient data access.** Patient endpoints require a
  **dedicated key** (`X-Patient-API-Key`, `PATIENT_DATA_API_KEY`) that is
  separate from the administrative key (`X-Admin-API-Key`). Keys are compared in
  constant time and the checks **fail closed** (HTTP 503) when unconfigured
  outside development.
- **No medical data in logs/errors.** Validation and error handling avoid echoing
  patient values; the endpoints validate all incoming data with Pydantic.
- **No unnecessary identifiers.** Profiles avoid storing direct personal
  identifiers; only the minimum needed for matching is kept.
- **Secrets stay in the environment** (see [`.env.example`](.env.example)); never
  commit real keys.
- **Not production-ready as-is.** The current API-key scheme is a **development
  scaffold**, not a production identity provider. Real deployments that process
  protected health information require an actual compliance assessment, a lawful
  basis/consent model, a data-retention policy, audit logging, and proper
  authentication/authorisation (e.g. OAuth2 + per-subject scoping) before use.
  TrialBridge makes **no regulatory-compliance claim**.
- **Clinical safety limits.** Results are **potential matches** based only on the
  information provided; unknowns are reported explicitly; no eligibility
  probability is computed and no eligible/ineligible label is produced. Final
  eligibility is always determined by authorised clinical investigators.

---

## Patient Experience (Phase 06)

Phase 06 adds the **patient-facing Next.js application** in `apps/web`, a typed,
safety-conscious client over the Phase 01–05 backend. It is a genuine part of the
product — not a mock — but it is deliberately a **thin presentation layer**: it
renders registry data returned by the API and never invents records, coordinates,
recruitment statuses or eligibility outcomes.

### Application structure

| Area | Routes | Purpose |
| --- | --- | --- |
| **Public** | `/`, `/trials`, `/trials/{registryId}`, `/about`, `/how-it-works`, `/privacy` | Landing, keyword/hybrid trial discovery, full trial detail with parsed criteria, sites & status history |
| **Patient workspace** | `/app/dashboard`, `/app/profile`, `/app/profile/onboarding`, `/app/medical`, `/app/matches`, `/app/matches/{evaluationId}`, `/app/saved`, `/app/settings` | Profile creation, medical facts, explainable matching, saved trials and connection settings |

Every `/app/*` route except Settings is wrapped in a **`PatientAccessGate`** so a
patient never sees gated UI without a connected session; Settings is where the
connection is made.

### Patient access model (development scaffold)

The backend protects patient-data routes with a dedicated `X-Patient-API-Key`
scope (least privilege, separate from the admin key). The frontend models this as
a **session** — `(apiKey, patientId)` — held in **`sessionStorage`** (cleared when
the tab closes) and exposed reactively. The key is attached **only** to
patient-scoped requests and is **never** placed in a URL.

> **SECURITY LIMITATION.** There is **no per-user identity or authorisation** in
> the backend yet. This key is a **development scaffold**, not real
> authentication, and it fails closed on the server. Never use real patient
> information with this build.

### Safety rules enforced in the UI

- **Three-state outcomes** are shown as `MATCH` / `DOES_NOT_MATCH` / `UNKNOWN`, and
  `UNKNOWN` is **never** styled as success or as a negative finding.
- **Missing information is preserved.** An omitted fact reads as *"nothing has been
  recorded here yet"* — never as *"none"*.
- **Registry status ≠ site availability.** A registry `RECRUITING` label is always
  rendered distinctly from (unverified) hospital availability.
- **Original registry wording is always retained** alongside any normalised text.
- **Distance / proximity never overrides clinical relevance**, and proximity is
  never treated as evidence of clinical eligibility.
- **Synthetic-data notice** is shown wherever patient data is entered or displayed.

### Running the frontend

```bash
cd apps/web
npm install
cp .env.example .env.local   # optional; sensible defaults apply
npm run dev                  # http://localhost:3000
```

By default the app proxies `/api/proxy/*` to `TRIALBRIDGE_API_ORIGIN`
(default `http://localhost:8000`), so no CORS setup is required for local
development. Set `NEXT_PUBLIC_API_BASE_URL` to point directly at a deployed API.
See [apps/web/README.md](apps/web/README.md) and
[apps/web/ARCHITECTURE.md](apps/web/ARCHITECTURE.md) for details.

### Frontend testing

```bash
cd apps/web
npm run lint        # ESLint
npm run typecheck   # tsc --noEmit
npm run test        # Vitest (jsdom + Testing Library)
npm run build       # production build
```

---

## Available API Endpoints

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | API and database connectivity health check |
| `GET` | `/api/v1/trials` | Public | Paginated list of normalized trials with filters (`status`, `country`, `city`, `condition`, `phase`, `study_type`, `registry_source`) |
| `GET` | `/api/v1/trials/search` | Public | Keyword search (`q`) + filters + pagination |
| `GET` | `/api/v1/trials/{registry_id}` | Public | Full normalized trial details, parsed criteria, sites, contacts, and status history |
| `GET` | `/api/v1/registries/status` | Public | Configured registries, integration readiness, trial counts, and latest sync telemetry |
| `GET` | `/api/v1/search/semantic` | Public | Semantic (natural-language) trial retrieval (`q`, `limit`, `status`, `country`, `phase`, `condition`) |
| `GET` | `/api/v1/search/hybrid` | Public | Hybrid (BM25 + semantic) trial retrieval with RRF ranking (`q`, `limit`, `country`, `city`, `phase`, `recruitment_status`, `condition`) |
| `POST` | `/api/v1/admin/sync/run` | `X-Admin-API-Key` | Adapter-driven synchronization for any registry (incremental by default) |
| `GET` | `/api/v1/admin/sync/status` | `X-Admin-API-Key` | Per-registry sync health, watermarks, capabilities, and scheduler config |
| `GET` | `/api/v1/admin/sync/history` | `X-Admin-API-Key` | Recent synchronization runs (`registry_code`, `limit`) |
| `GET` | `/api/v1/admin/sync/errors` | `X-Admin-API-Key` | Recent ingestion/normalization failures for troubleshooting |
| `POST` | `/api/v1/admin/sync/clinicaltrials` | `X-Admin-API-Key` | Triggers idempotent ClinicalTrials.gov API v2 ingestion (Phase 01 route, retained) |
| `POST` | `/api/v1/admin/semantic/reindex` | `X-Admin-API-Key` | Full or bounded semantic (re-)indexing of stored trials |
| `GET` | `/api/v1/admin/semantic/status` | `X-Admin-API-Key` | Semantic index health, embedding configuration, and latest run |
| `GET` | `/api/v1/admin/hybrid/status` | `X-Admin-API-Key` | Hybrid index health (keyword + semantic) and effective ranking configuration |
| `GET` | `/api/v1/admin/hybrid/diagnostics` | `X-Admin-API-Key` | Per-request hybrid retrieval breakdown (counts, duplicates, latency, failed components) |
| `POST` | `/api/v1/admin/hybrid/reindex` | `X-Admin-API-Key` | (Re-)build the BM25 keyword index from stored trials |
| `POST` | `/api/v1/patients` | `X-Patient-API-Key` | Create a patient profile (synthetic/authorised) with provenance-tagged facts |
| `GET` | `/api/v1/patients/{patient_id}` | `X-Patient-API-Key` | Retrieve a patient profile (returns `404` if unknown) |
| `POST` | `/api/v1/patients/{patient_id}/match` | `X-Patient-API-Key` | Discover relevant trials via hybrid search and evaluate criteria → explainable potential matches |
| `GET` | `/api/v1/patients/{patient_id}/matches` | `X-Patient-API-Key` | Paginated evaluation history for a patient profile |
| `GET` | `/api/v1/matches/{evaluation_id}` | `X-Patient-API-Key` | Full criterion-by-criterion evaluation with evidence and missing information |
| `GET` | `/api/v1/trials/{registry_id}/eligibility-criteria` | Public | Structured (extracted) eligibility criteria for a trial (original text always retained) |
| `POST` | `/api/v1/trials/{registry_id}/eligibility-criteria/extract` | `X-Admin-API-Key` | Extract/re-extract structured criteria for a trial (optional LLM interpretation via request body) |

---

## ClinicalTrials.gov Integration

- Official API docs: https://clinicaltrials.gov/data-api/api
- Endpoint: `https://clinicaltrials.gov/api/v2/studies`
- Supported verified parameters: `query.cond`, `query.locn`, `query.term`, `filter.overallStatus`, `filter.advanced=AREA[LocationCountry]...`, `pageSize`, `pageToken`, `countTotal`.
- Supports single-study retrieval via `GET /api/v2/studies/{nctId}`.
- Handles pagination (`nextPageToken`), timeouts, HTTP 429 (`Retry-After` respected), transient 5xx retries, malformed JSON, and missing fields gracefully.
- Tracks `last_fetched_at`, `registry_last_updated_date`, `content_hash` (for change detection), full `raw_payload`, `trial_status_history`, and per-study `sync_failures`.
- Preserves all 9 official recruitment statuses (`NOT_YET_RECRUITING`, `RECRUITING`, `ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`, `COMPLETED`, `SUSPENDED`, `TERMINATED`, `WITHDRAWN`, `UNKNOWN`) without conflating active studies with recruiting ones.

---

## CTRI Integration Limitations

TrialBridge prepares an adapter interface (`BaseRegistryConnector` + `CTRIConnector`) for **Clinical Trials Registry – India (https://ctri.nic.in/)**, but keeps CTRI **disabled** (`PENDING_AUTHORIZED_ACCESS`):

- CTRI exposes a public CAPTCHA-protected web search but **no documented public REST API** for automated ingestion.
- TrialBridge strictly prohibits CAPTCHA bypassing and unauthorised web scraping.
- The sanctioned machine-readable route is the **WHO ICTRP** redistributed dataset (weekly CSV/XML), which is why a pending `WHOICTRPConnector` also exists.
- Authorised structured-data or official API access (e.g., via ICMR-NIMS) must be secured before enabling CTRI.

The rest of the application continues to function without CTRI automation: a CTRI sync attempt is recorded as an explanatory `FAILED` run rather than raising.

See [docs/ctri-integration.md](docs/ctri-integration.md) and [docs/registry-capabilities.md](docs/registry-capabilities.md) for full details.

---

## Running Tests & Linting

```bash
cd apps/api
pytest
ruff check app tests
ruff format --check app tests
```

All automated tests use mocked HTTP transports and isolated SQLite databases — they do **not** depend on live ClinicalTrials.gov availability. Semantic tests **inject a mocked/deterministic embedding model and an in-process vector store**, so CI never downloads a real model or requires ChromaDB. Hybrid-search tests **stub the keyword and semantic retrieval components** so RRF fusion, weighting, deduplication and graceful degradation are deterministic and offline (the BM25 index itself is dependency-free). Phase 05 tests use **synthetic fixtures only** and cover profile validation, missing/unknown information, age-range and numeric-threshold evaluation, unit conversion, inclusion/exclusion polarity, all three outcome states, ambiguous/unsupported criteria, invalid LLM responses, evaluation history, and patient-data authorization/access control — including an explicit assertion that missing information is **never** converted into a positive match.

---

## Current Development Status

### Completed (Phase 01)
- [x] Modular monorepo foundation (`apps/api`, `apps/web`, `infrastructure`, `scripts`, `docs`)
- [x] PostgreSQL-ready SQLAlchemy 2.0 schema & Alembic migration (`0001_initial_schema`)
- [x] ClinicalTrials.gov API v2 connector with retries, rate-limit handling, and pagination
- [x] Trial normalization, inclusion/exclusion parsing, content-hash change detection, and raw payload preservation
- [x] Recruitment status enum + immutable change history + `UNVERIFIED` hospital availability separation
- [x] CTRI adapter interface and documented pending status
- [x] FastAPI v1 endpoints with protected admin sync route
- [x] Automated unit & API integration tests
- [x] Docker Compose setup & documentation

### Completed (Phase 02)
- [x] Incremental synchronization from ClinicalTrials.gov API v2 with `LastUpdatePostDate` watermarks and overlap
- [x] Field-level change detection with immutable `trial_change_history`
- [x] Multi-registry provenance (`trial_sources`) without auto-merging unrelated studies
- [x] Normalized recruitment status mapping + status change history (original status preserved)
- [x] Modular registry adapter architecture with declared capabilities (ClinicalTrials.gov, CTRI, WHO ICTRP)
- [x] CTRI access investigation documented (pending authorised connector)
- [x] Internal data-freshness classification (`FRESH` / `NEEDS_REVALIDATION` / `STALE` / `SOURCE_UNAVAILABLE`)
- [x] Background synchronization scheduler (APScheduler, env-configurable)
- [x] Protected administrative monitoring endpoints (`status` / `history` / `errors` / `run`)
- [x] Automated tests for ingestion, dedup, change detection, retries, pagination, adapters & freshness

### Completed (Phase 03)
- [x] Configurable embedding engine (Sentence Transformers baseline with graceful fallback; model name/version recorded)
- [x] Trial document preparation into semantically distinct variants (overview / conditions & interventions / eligibility)
- [x] ChromaDB-backed persistent vector retrieval with an in-process fallback
- [x] Content-hash idempotent indexing (upsert by stable document id; no duplicates; re-index only on change; stale-vector pruning)
- [x] Semantic retrieval resolved against PostgreSQL with configurable limits and metadata filters
- [x] Public `GET /api/v1/search/semantic` and protected `/api/v1/admin/semantic/*` endpoints
- [x] Modular sync→index integration (`on_trial_changed` hook, `SEMANTIC_INDEX_ON_SYNC`) and `scripts/reindex_semantic.py`
- [x] Automated tests with mocked embedding models (no real model download in CI)

### Completed (Phase 04)
- [x] Dependency-free in-process Okapi BM25 keyword index (configurable `k1`/`b`)
- [x] Query/document normalisation and tokenisation with a curated clinical-abbreviation map
- [x] Keyword indexing over the same trial document variants as semantic search (stable ids; stale-document removal; no duplicates)
- [x] Hybrid retrieval service fusing BM25 + semantic results with configurable Reciprocal Rank Fusion (RRF `k` and per-channel weights)
- [x] Configurable relevance ranking signals (condition, title, intervention, geography, freshness; status off by default) with per-result ranking explanations
- [x] Relevance-aware filters applied authoritatively across both channels
- [x] Public `GET /api/v1/search/hybrid` and protected `/api/v1/admin/hybrid/{status,diagnostics,reindex}` endpoints
- [x] Graceful degradation and per-request diagnostics (partial results, component counts, duplicates, latency, failed components)
- [x] Automated tests for BM25 indexing, RRF fusion, weighting, dedup, filters, missing records, single-channel failure, empty/invalid queries, and explanations

### Completed (Phase 05)
- [x] Provenance-first patient profile model (source, recording time, status, confidence, units) with missing/unknown as first-class states and per-profile fact de-duplication
- [x] Deterministic structured eligibility-criteria extraction preserving original registry text (`requires_review` instead of force-fitting)
- [x] Three-state criterion-level evaluation engine (MATCH / DOES_NOT_MATCH / UNKNOWN) with unit normalisation/validation and fail-closed safety rules
- [x] Optional, disabled-by-default LLM interpretation layer with Pydantic-validated structured outputs (cannot invent patient facts; never declares eligibility)
- [x] Explainable matching service: relevant-trial discovery via hybrid search, criterion-by-criterion results, supporting evidence, missing-information detection, evaluation versioning & history
- [x] Schema + migration `0004_patient_eligibility` (`patient_profiles`, `patient_medical_facts`, `trial_eligibility_criteria`, `eligibility_evaluations`, `eligibility_criterion_results`, `eligibility_evidence`)
- [x] Patient (`X-Patient-API-Key`) and trial-criteria endpoints with least-privilege scoping, fail-closed auth and validation
- [x] Synthetic-fixture test suite covering validation, all three outcomes, unit conversion, inclusion/exclusion, ambiguous criteria, invalid LLM responses, history and access control

### Completed (Phase 06)
- [x] Patient-facing Next.js 15 (App Router) + React 19 + TypeScript (strict) + Tailwind CSS application in `apps/web`
- [x] Typed API client (single `ApiError` normalisation, patient-key scoping, abort support) and TanStack Query data hooks mirroring the backend contract 1:1
- [x] Public experience: landing, hybrid trial discovery with filters, full trial detail (criteria, sites, status history), about/how-it-works/privacy
- [x] Patient workspace routes: dashboard, profile, onboarding, medical, matches, match evaluation detail, saved, settings — all gated by `PatientAccessGate`
- [x] Explainable match workbench and criterion-by-criterion evaluation views using the three-state (MATCH / DOES_NOT_MATCH / UNKNOWN) vocabulary
- [x] Session management (`sessionStorage`; cleared on tab close) with the patient key attached only to patient-scoped requests
- [x] Safety rules enforced in the UI: registry status ≠ site availability, missing information preserved (never as "none"), `UNKNOWN` never styled as success, synthetic-data notices
- [x] Vitest + Testing Library suite (9 files / 58 tests) covering the client, session store, patient helpers, onboarding schema, access gate and views
- [x] Frontend docs (`apps/web/README.md`, `apps/web/ARCHITECTURE.md`)

### Completed (Phase 07)
- [x] Extended research-site data model with address, coordinates, geocoding provenance, registry update, verification metadata and deduplication (`0005_site_geolocation`)
- [x] Modular geocoding service (`app/services/geocoding_service.py`) with configurable providers, persistent caching (`geocode_cache`), rate-limit handling and fail-safe preservation of un-geocoded addresses
- [x] Haversine distance calculations in kilometres (`app/services/geo.py`) with strict coordinate validation and no server-IP fallback
- [x] Research-centre discovery APIs: `GET /api/v1/sites`, `/nearby`, `/{site_id}`, `/{site_id}/trials`, `/verification-states`, `POST /{site_id}/verification` (admin), and `GET /api/v1/trials/{registry_id}/sites`
- [x] Explicit site verification states (`UNVERIFIED`, `REGISTRY_REPORTED`, `SOURCE_CONFIRMED`, `MANUALLY_VERIFIED`, `STALE`) distinct from hospital-level participant availability
- [x] Location-aware hybrid search supporting `country`, `state`, `city`, `latitude`, `longitude`, and `radius_km` without letting distance override clinical relevance
- [x] Frontend `/centres` discovery page (interactive Leaflet + MarkerCluster map, map/list toggle, location selector, radius & filters) and `/centres/[siteId]` detail page
- [x] Opt-in patient location experience storing only coarse (~1 km) browser-local coordinates when device geolocation is explicitly requested
- [x] Backend (294 tests) and frontend (76 tests) test suites covering normalization, geocoding failures, duplicate sites, coordinate validation, distances, radius filtering, verification states and location privacy

### Planned Next Phases
- [ ] Authorised CTRI structured-data integration (via ICMR-NIMS or WHO ICTRP dataset)
- [ ] Authorised hospital-level availability verification workflow
- [ ] Shared/persistent keyword index for multi-worker deployments
- [ ] Production identity provider (OAuth2 + per-subject scoping) and audit logging for patient data

---

## Geolocation & Research Centre Discovery (Phase 07)

Phase 07 adds geographically useful clinical trial and research-centre discovery while keeping distance strictly secondary to clinical relevance and registry verification distinct from hospital-level slot availability.

### Key Endpoints

```bash
# List research centres with composable filters
curl "http://localhost:8000/api/v1/sites?country=India&city=Mumbai&status=RECRUITING"

# Find nearest centres within 50 km of explicit coordinates (km)
curl "http://localhost:8000/api/v1/sites/nearby?latitude=19.076&longitude=72.8777&radius_km=50"

# Get a centre's profile and associated trials
curl "http://localhost:8000/api/v1/sites/<site_id>"
curl "http://localhost:8000/api/v1/sites/<site_id>/trials"

# Get centres listed for a trial
curl "http://localhost:8000/api/v1/trials/NCT00000001/sites"

# List verification state meanings
curl "http://localhost:8000/api/v1/sites/verification-states"

# Location-aware hybrid search (distance never overrides clinical relevance)
curl "http://localhost:8000/api/v1/search/hybrid?q=diabetes&latitude=19.076&longitude=72.8777&radius_km=100"
```

### Site Verification States

| State | Meaning |
| --- | --- |
| `UNVERIFIED` | Appears on a trial record with no link back to a registry listing or authoritative source. |
| `REGISTRY_REPORTED` | Listed by the source registry feed. Does **not** confirm the centre is currently enrolling. |
| `SOURCE_CONFIRMED` | Re-confirmed against an authoritative source after ingestion. |
| `MANUALLY_VERIFIED` | Confirmed by an authorised operator (`POST /api/v1/sites/{site_id}/verification`, protected by `X-Admin-API-Key`) with method, source, and timestamp recorded. |
| `STALE` | Previous verification is outdated and should be re-checked. |

### Privacy & Known Data Limitations

- **Opt-in location:** TrialBridge never requires location permission and never substitutes the server's IP-derived location.
- **Coarse storage:** Device coordinates are rounded to 2 decimal places (~1.1 km) and kept only in browser storage (`localStorage`); city/postal-code preferences store text only.
- **No invented coordinates:** Addresses that cannot be geocoded are preserved as text with `has_coordinates=false` and excluded from distance/map plotting rather than assigned guessed positions.
- **OpenStreetMap attribution:** The frontend uses Leaflet + `leaflet.markercluster` with configurable OpenStreetMap-compatible tiles (`NEXT_PUBLIC_MAP_TILE_URL` / `NEXT_PUBLIC_MAP_ATTRIBUTION`), with no secret API keys exposed in client code.

---

## License

MIT License — see [LICENSE](LICENSE).
