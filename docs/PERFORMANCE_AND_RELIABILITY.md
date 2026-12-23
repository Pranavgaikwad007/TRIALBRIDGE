# TrialBridge — Performance & Reliability Report (Phase 14)

**Assessment Date:** 2026-12-23  
**Environment:** Local development machine (Windows, Python 3.14, SQLite in-memory/temp DB, deterministic offline embedder, in-memory BM25 & vector store).

## 1. Reproducible Measured Benchmarks

From `scripts/run_evaluation.py --output eval/latest_report.json` (dataset v1.0.0: 6 synthetic trials, 8 queries, 6 extraction cases, 8 matching cases):

| Operation | Mean Latency (ms) | Notes |
|---|---|---|
| BM25 keyword retrieval | `0.0474` ms | In-memory Okapi BM25 (`k1=1.5`, `b=0.75`) |
| Semantic baseline retrieval | `0.6096` ms | `trialbridge-deterministic-feature-hash` (256-d) |
| Hybrid RRF fusion | `0.0046` ms | Fusion step only (`k=60`) |

> **Important:** These numbers represent in-process baseline overhead on a tiny 6-trial QA corpus. They are **not** production load-test benchmarks with PostgreSQL, real Sentence-Transformers embeddings, ChromaDB disk I/O, or concurrent network traffic. Load testing on target staging infrastructure is required before public launch.

## 2. Architecture & Reliability Characteristics

- **Database connection pooling (`app/core/database.py`):** PostgreSQL uses `pool_pre_ping=True`, `pool_size=5`, `max_overflow=10`. SQLite enables `PRAGMA foreign_keys=ON`.
- **Pagination:** Enforced on `/api/v1/trials`, `/api/v1/sites`, `/api/v1/patients/{id}/matches`, `/api/v1/patients/me/enquiries`, `/api/v1/institutions/me/enquiries`, `/api/v1/admin/institutions`, and `/api/v1/auth/admin/audit-events`.
- **Graceful partial degradation:** Hybrid search returns partial results with `failed_components` diagnostics if either BM25 or semantic retrieval fails.
- **Registry fault isolation:** External registry timeouts/failures are caught and persisted in sync error logs without corrupting existing normalized trials.
- **Idempotent sync:** Content hashes (`content_hash`) and unique constraints (`uq_trials_source_registry_id`, `uq_trial_location_site_key`) allow safe retries after restarts.
- **Health probes:** `/health/live` (process liveness), `/health/ready` (DB connectivity), `/health` (backward-compatible full check).
- **Graceful shutdown:** FastAPI lifespan shuts down `SyncScheduler` cleanly on exit.

## 3. Caching & Privacy
- API security middleware sets `Cache-Control: no-store` by default, preventing accidental proxy/browser caching of patient or authentication responses.
- No sensitive patient data is stored in shared caches.

## 4. Open Reliability Items
- **Dedicated sync worker:** In multi-worker deployments (`UVICORN_WORKERS > 1`), disable `SYNC_SCHEDULER_ENABLED` on API workers and run a single dedicated scheduler process.
- **Shared rate limiter & indexes:** Replace in-memory BM25, fallback vector store, and rate limiter with persistent shared services for horizontal scaling.
- **Vector/Chroma health in `/health/ready`:** Currently verifies PostgreSQL/SQLite connectivity; extend to probe ChromaDB when real vector store is enabled in production.
