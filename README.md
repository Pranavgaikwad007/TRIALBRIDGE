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
| **Future Retrieval & AI** | ChromaDB, Sentence Transformers, BM25, Reciprocal Rank Fusion, LLM eligibility assessment |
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
        Repo["SQLAlchemy Repositories"]
        REST["REST API (/health, /api/v1/*)"]
    end

    DB[("PostgreSQL 16")]
    Web["apps/web (Planned Next.js UI)"]

    CTG --> Conn
    CTRI -. "Interface ready" .-> Conn
    WHO -. "Interface ready" .-> Conn
    Conn --> Norm --> Ing --> Changes --> Repo --> DB
    Sync --> Ing
    Repo --> Fresh
    REST --> Repo
    Web -. "Planned" .-> REST
```

### Monorepo Structure

```text
TRIALBRIDGE/
├── apps/
│   ├── api/
│   │   ├── alembic/              # Migrations (0001_initial_schema, 0002_sync_intelligence)
│   │   ├── app/
│   │   │   ├── api/v1/           # FastAPI routes (health, trials, registries, admin)
│   │   │   ├── core/             # Settings, DB engine/session, logging, admin security
│   │   │   ├── integrations/
│   │   │   │   └── registries/   # Adapter contract, factory, ClinicalTrials.gov, CTRI, WHO ICTRP
│   │   │   ├── models/           # SQLAlchemy ORM models & domain enums
│   │   │   ├── repositories/     # Persistence & query repositories
│   │   │   ├── schemas/          # Pydantic request/response & normalized schemas
│   │   │   ├── services/         # Normalizer, eligibility parser, change detection,
│   │   │   │                     #   freshness, ingestion, sync & scheduler
│   │   │   └── main.py           # FastAPI application entrypoint (starts scheduler)
│   │   ├── tests/                # Pytest suite with mocked HTTP transport & fixtures
│   │   ├── alembic.ini
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── requirements.txt
│   └── web/                      # Reserved for Next.js frontend (architecture documented)
├── docs/
│   ├── architecture.md           # System, sync & ER diagrams
│   ├── registry-capabilities.md  # Registry capability matrix & gaps
│   └── ctri-integration.md       # CTRI compliance & access investigation notes
├── infrastructure/
│   └── docker-compose.yml        # PostgreSQL 16 + FastAPI stack
├── scripts/
│   ├── init_db.py                # Local schema initializer & registry seeder
│   └── sync_clinicaltrials.py    # CLI sync runner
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

## Available API Endpoints

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | API and database connectivity health check |
| `GET` | `/api/v1/trials` | Public | Paginated list of normalized trials with filters (`status`, `country`, `city`, `condition`, `phase`, `study_type`, `registry_source`) |
| `GET` | `/api/v1/trials/search` | Public | Keyword search (`q`) + filters + pagination |
| `GET` | `/api/v1/trials/{registry_id}` | Public | Full normalized trial details, parsed criteria, sites, contacts, and status history |
| `GET` | `/api/v1/registries/status` | Public | Configured registries, integration readiness, trial counts, and latest sync telemetry |
| `POST` | `/api/v1/admin/sync/run` | `X-Admin-API-Key` | Adapter-driven synchronization for any registry (incremental by default) |
| `GET` | `/api/v1/admin/sync/status` | `X-Admin-API-Key` | Per-registry sync health, watermarks, capabilities, and scheduler config |
| `GET` | `/api/v1/admin/sync/history` | `X-Admin-API-Key` | Recent synchronization runs (`registry_code`, `limit`) |
| `GET` | `/api/v1/admin/sync/errors` | `X-Admin-API-Key` | Recent ingestion/normalization failures for troubleshooting |
| `POST` | `/api/v1/admin/sync/clinicaltrials` | `X-Admin-API-Key` | Triggers idempotent ClinicalTrials.gov API v2 ingestion (Phase 01 route, retained) |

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

All automated tests use mocked HTTP transports and isolated SQLite databases — they do **not** depend on live ClinicalTrials.gov availability.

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

### Planned Next Phases
- [ ] Hybrid retrieval (BM25 + Sentence Transformers + ChromaDB + Reciprocal Rank Fusion)
- [ ] LLM-assisted eligibility comparison with citations and missing-information detection
- [ ] Patient-facing Next.js + TypeScript + Tailwind CSS UI in `apps/web`
- [ ] Authorised CTRI structured-data integration (via ICMR-NIMS or WHO ICTRP dataset)
- [ ] Authorised hospital-level availability verification workflow

---

## License

MIT License — see [LICENSE](LICENSE).
