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

    subgraph API["apps/api (FastAPI)"]
        Conn["Registry Connectors"]
        Norm["Normalizer & Eligibility Parser"]
        Ing["Ingestion Service"]
        Repo["SQLAlchemy Repositories"]
        REST["REST API (/health, /api/v1/*)"]
    end

    DB[("PostgreSQL 16")]
    Web["apps/web (Planned Next.js UI)"]

    CTG --> Conn
    CTRI -. "Interface ready" .-> Conn
    Conn --> Norm --> Ing --> Repo --> DB
    REST --> Repo
    Web -. "Planned" .-> REST
```

### Monorepo Structure

```text
TRIALBRIDGE/
├── apps/
│   ├── api/
│   │   ├── alembic/              # Database migrations (0001_initial_schema)
│   │   ├── app/
│   │   │   ├── api/v1/           # FastAPI route handlers (health, trials, registries, admin)
│   │   │   ├── core/             # Settings, DB engine/session, logging, admin security
│   │   │   ├── integrations/
│   │   │   │   └── registries/   # Base interface, ClinicalTrials.gov v2, pending CTRI adapter
│   │   │   ├── models/           # SQLAlchemy ORM models & domain enums
│   │   │   ├── repositories/     # Persistence & query repositories
│   │   │   ├── schemas/          # Pydantic request/response & normalized schemas
│   │   │   ├── services/         # Eligibility parser, normalizer, ingestion & read services
│   │   │   └── main.py           # FastAPI application entrypoint
│   │   ├── tests/                # Pytest suite with mocked HTTP transport & fixtures
│   │   ├── alembic.ini
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── requirements.txt
│   └── web/                      # Reserved for Next.js frontend (architecture documented)
├── docs/
│   ├── architecture.md           # Detailed system & ER diagrams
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

### Option 2: Protected admin endpoint

```bash
curl -X POST http://localhost:8000/api/v1/admin/sync/clinicaltrials \
  -H "Content-Type: application/json" \
  -H "X-Admin-API-Key: <your-admin-api-key>" \
  -d '{"condition": "diabetes", "country": "India", "statuses": ["RECRUITING"], "page_size": 10, "max_studies": 20}'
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
| `POST` | `/api/v1/admin/sync/clinicaltrials` | `X-Admin-API-Key` | Triggers idempotent ClinicalTrials.gov API v2 ingestion (fails closed if unconfigured) |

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

- No confirmed public REST API is used.
- TrialBridge strictly prohibits CAPTCHA bypassing and unauthorised web scraping.
- Authorised structured-data or official API access (e.g., via ICMR-NIMS or WHO ICTRP feeds) must be investigated before enabling CTRI.

See [docs/ctri-integration.md](docs/ctri-integration.md) for details.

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

### Planned Next Phases
- [ ] Hybrid retrieval (BM25 + Sentence Transformers + ChromaDB + Reciprocal Rank Fusion)
- [ ] LLM-assisted eligibility comparison with citations and missing-information detection
- [ ] Patient-facing Next.js + TypeScript + Tailwind CSS UI in `apps/web`
- [ ] Authorised CTRI structured-data integration
- [ ] Authorised hospital-level availability verification workflow

---

## License

MIT License — see [LICENSE](LICENSE).
