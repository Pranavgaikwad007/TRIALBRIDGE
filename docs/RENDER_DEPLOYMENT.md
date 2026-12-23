# TrialBridge — Render Deployment Guide (Phase 17)

Render is the primary native deployment platform for TrialBridge (replacing Docker Desktop as a deployment requirement). Dockerfiles remain in the repository strictly for local portability.

## 1. Architecture (Single Region: `oregon`)

| Service | Render Type | Runtime | Root Dir | Network Exposure |
|---|---|---|---|---|
| `trialbridge-web` | Web Service | Node.js `22.14.0` | `apps/web` | Public HTTPS |
| `trialbridge-api` | Web Service | Python `3.12.9` | `apps/api` | Public HTTPS |
| `trialbridge-db` | PostgreSQL 16 | Managed | — | Private internal only |
| `trialbridge-redis` | Key Value | Managed Redis-compatible | — | Private internal only (`ipAllowList: []`) |
| `trialbridge-sync-worker` | Background Worker | Python `3.12.9` | `apps/api` | Internal only (no HTTP port) |

## 2. Step-by-Step Blueprint Deployment

1. Push the repository branch (`phase-17-render-deployment` or merged `main`) to GitHub.
2. In the **Render Dashboard**, select **New → Blueprint**, connect the GitHub repository, and select `render.yaml`.
3. Provide the required `sync: false` environment values (see [RENDER_ENVIRONMENT_VARIABLES.md](RENDER_ENVIRONMENT_VARIABLES.md)) before starting the first deploy.
   - Generate `AUTH_JWT_SECRET` (>= 32 random characters).
   - Generate distinct `ADMIN_API_KEY` and `PATIENT_DATA_API_KEY`.
   - Set `CORS_ORIGINS` to the exact `trialbridge-web` HTTPS origin (never `*`).
   - Set `FRONTEND_BASE_URL` to the exact `trialbridge-web` HTTPS origin.
   - Set `NEXT_PUBLIC_API_BASE_URL` on `trialbridge-web` to the exact `trialbridge-api` HTTPS URL (no trailing slash), then redeploy `trialbridge-web` so Next.js bakes it into the client bundle.
4. Confirm `trialbridge-api` pre-deploy command (`alembic upgrade head`) succeeded and `GET /health/ready` returns HTTP `200` with `database: "ok"` and `redis: "ok"`.
5. Confirm `trialbridge-sync-worker` logs show `TrialBridge dedicated sync worker running.` and `trialbridge-api` logs show `Sync scheduler disabled`.

## 3. Vector Store / ChromaDB Strategy
Render service filesystems are ephemeral. Do **not** rely on local container disk for durable ChromaDB vectors:
- Default Blueprint uses `VECTOR_STORE_PROVIDER=auto` (falls back to reproducible in-process store + deterministic hash embedder when ChromaDB is absent).
- If enabling ChromaDB in production, attach a Render **Persistent Disk** to `trialbridge-api` (or point to an external managed vector DB) and set `CHROMA_PERSIST_DIRECTORY` to the mounted disk path.
- After any fresh disk or model change, rebuild from authoritative PostgreSQL records via `POST /api/v1/admin/semantic/reindex` or `scripts/reindex_semantic.py`.
