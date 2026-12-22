# TrialBridge

**AI-Powered Clinical Trial Discovery and Patient Matching Platform**

TrialBridge helps patients discover relevant clinical trials across Indian and international registries by aggregating public registry records, normalizing eligibility criteria and site information, tracking recruitment status changes accurately, and linking back to official trial listings.

> **Safety Notice (Phase 01):** TrialBridge uses **public clinical trial metadata only**. It does **not** collect patient medical information, does **not** fabricate clinical trial records or recruitment statuses, and explicitly marks hospital-level participant availability as `UNVERIFIED` unless confirmed through an authorised source.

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
| **Retrieval & AI (Phase 03 + 04)** | Hybrid retrieval: dependency-free Okapi BM25 keyword search + Sentence Transformers / ChromaDB semantic search, fused with Reciprocal Rank Fusion and configurable relevance signals. LLM eligibility assessment is planned |
| **Frontend (Prepared)** | Next.js, TypeScript, Tailwind CSS (`apps/web/ARCHITECTURE.md`) |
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
    Web["apps/web (Planned Next.js UI)"]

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
    Web -. "Planned" .-> REST
```

### Monorepo Structure

```text
TRIALBRIDGE/
├── apps/
│   ├── api/
│   │   ├── alembic/              # Migrations (0001_initial_schema, 0002_sync_intelligence, 0003_semantic_index)
│   │   ├── app/
│   │   │   ├── api/v1/           # FastAPI routes (health, trials, registries, search,
│   │   │   │                     #   admin, admin/semantic, admin/hybrid)
│   │   │   ├── core/             # Settings, DB engine/session, logging, admin security
│   │   │   ├── integrations/
│   │   │   │   ├── registries/   # Adapter contract, factory, ClinicalTrials.gov, CTRI, WHO ICTRP
│   │   │   │   ├── bm25/         # BM25 contract, tokenizer, in-process Okapi BM25 index
│   │   │   │   └── vector_store/ # Vector store contract, ChromaDB & in-memory backends
│   │   │   ├── models/           # SQLAlchemy ORM models & domain enums
│   │   │   ├── repositories/     # Persistence & query repositories
│   │   │   ├── schemas/          # Pydantic request/response & normalized schemas
│   │   │   ├── services/         # Normalizer, eligibility parser, change detection, freshness,
│   │   │   │                     #   ingestion, sync & scheduler, embedding, trial documents,
│   │   │   │                     #   semantic index & semantic search, BM25 index & hybrid search
│   │   │   └── main.py           # FastAPI application entrypoint (starts scheduler)
│   │   ├── tests/                # Pytest suite with mocked HTTP transport & fixtures
│   │   ├── alembic.ini
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── requirements.txt
│   └── web/                      # Reserved for Next.js frontend (architecture documented)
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

All automated tests use mocked HTTP transports and isolated SQLite databases — they do **not** depend on live ClinicalTrials.gov availability. Semantic tests **inject a mocked/deterministic embedding model and an in-process vector store**, so CI never downloads a real model or requires ChromaDB. Hybrid-search tests **stub the keyword and semantic retrieval components** so RRF fusion, weighting, deduplication and graceful degradation are deterministic and offline (the BM25 index itself is dependency-free).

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

### Planned Next Phases
- [ ] LLM-assisted eligibility comparison with citations and missing-information detection
- [ ] Patient-facing Next.js + TypeScript + Tailwind CSS UI in `apps/web`
- [ ] Authorised CTRI structured-data integration (via ICMR-NIMS or WHO ICTRP dataset)
- [ ] Authorised hospital-level availability verification workflow
- [ ] Shared/persistent keyword index for multi-worker deployments

---

## License

MIT License — see [LICENSE](LICENSE).
