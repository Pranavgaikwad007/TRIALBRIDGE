# TrialBridge — Deployment Guide

This document covers local development, staging, and production deployment
of the TrialBridge platform.

> **Status:** Infrastructure is implemented and tested locally. Staging and
> production deployments require access to external infrastructure (a Linux
> server or cloud VM, DNS, and GitHub Secrets). The steps below are exact
> and reproducible once that infrastructure is available.

---

## Architecture overview

```
Internet
    │
    ▼
 Caddy (reverse proxy, TLS)
    │
    ├─► Next.js frontend (port 3000, internal)
    │
    └─► FastAPI backend (port 8000, internal)
           │
           └─► PostgreSQL 16 (port 5432, internal-only)
                   ChromaDB (file-based, /app/.chroma volume)
```

All services run as non-root containers. PostgreSQL and ChromaDB are never
exposed outside the Docker network. Caddy handles TLS automatically via Let's
Encrypt.

---

## Required services

| Service | Minimum version | Notes |
|---------|----------------|-------|
| Docker | 24.x | Compose plugin v2 |
| PostgreSQL | 16 | Managed or self-hosted |
| Node.js | 20 LTS | Build only; not in production image |
| Python | 3.12 | Build only; not needed outside Docker |

---

## Environment variables

All variables are documented in `.env.example` at the repository root.
Variables marked `[REQUIRED in production]` cause the application to refuse
to start in `APP_ENV=production` if unset.

Critical production secrets:

| Variable | Purpose |
|----------|---------|
| `POSTGRES_PASSWORD` | PostgreSQL password |
| `AUTH_JWT_SECRET` | JWT signing secret (32+ bytes) |
| `ADMIN_API_KEY` | Admin endpoint protection |
| `PATIENT_DATA_API_KEY` | Patient data endpoint protection |
| `FIELD_ENCRYPTION_KEY` | Optional at-rest field encryption |

Generate safe random values with:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Local development deployment

### Prerequisites

- Docker Desktop (or Docker Engine + Compose plugin)
- Python 3.12 for running scripts outside Docker

### Steps

```bash
# 1. Clone the repository.
git clone https://github.com/Pranavgaikwad007/TRIALBRIDGE.git
cd TRIALBRIDGE

# 2. Create the .env file from the template.
cp .env.example .env
# Edit .env as needed. The defaults work for local development.

# 3. Start PostgreSQL and the API.
docker compose -f infrastructure/docker-compose.yml up -d

# 4. Verify the API is healthy.
curl http://localhost:8000/health/live

# 5. Start the frontend in development mode (hot reload).
cd apps/web
cp .env.example .env.local
npm install
npm run dev
# Frontend available at http://localhost:3000
```

### Stop services

```bash
docker compose -f infrastructure/docker-compose.yml down
# To also wipe database volumes (destructive!):
# docker compose -f infrastructure/docker-compose.yml down -v
```

---

## Staging deployment

### Prerequisites

- A Linux server (Ubuntu 22.04+ recommended) with Docker and Compose installed
- DNS A record pointing your staging domain to the server's IP
- GitHub repository secrets configured (see docs/CI_CD.md)

### Steps

```bash
# On the staging server:

# 1. Clone the repository.
git clone https://github.com/Pranavgaikwad007/TRIALBRIDGE.git /opt/trialbridge
cd /opt/trialbridge

# 2. Create the .env file with staging values.
cp .env.example .env
# Set all [REQUIRED in production] variables.
# Set APP_ENV=staging

# 3. Set the domain in infrastructure/Caddyfile or via environment variable.
export TRIALBRIDGE_DOMAIN=staging.example.org

# 4. Pull images and start all services.
export APP_VERSION=<version-tag>
docker compose \
  -f infrastructure/docker-compose.yml \
  -f infrastructure/docker-compose.prod.yml \
  up -d

# 5. Verify health.
curl https://staging.example.org/health/ready
```

The CI/CD pipeline (see docs/CI_CD.md) automates these steps on every tag push.

---

## Production deployment

Production deployment is identical to staging with these additional requirements:

1. The `production` GitHub environment must have required reviewers configured.
   This enforces a manual approval gate before the pipeline deploys.

2. All `[REQUIRED in production]` environment variables must be set.

3. The PostgreSQL password and all secret keys must be unique to production
   and NOT shared with staging.

4. Database backups must be running before go-live (see docs/BACKUP_AND_RECOVERY.md).

5. HTTPS must be verified end-to-end before accepting any user traffic.

### Post-deployment checklist

- [ ] `GET /health/live` returns HTTP 200
- [ ] `GET /health/ready` returns HTTP 200
- [ ] Frontend loads at the production domain over HTTPS
- [ ] Authentication flow works (register → login → refresh → logout)
- [ ] Trial search returns results
- [ ] No secrets appear in application logs

---

## Database migrations

Migrations run automatically in the API container's entrypoint (`alembic upgrade head`).

To run migrations manually:
```bash
docker compose -f infrastructure/docker-compose.yml exec api alembic upgrade head
```

To check migration status:
```bash
docker compose -f infrastructure/docker-compose.yml exec api alembic current
```

To roll back one revision:
```bash
docker compose -f infrastructure/docker-compose.yml exec api alembic downgrade -1
```

**NEVER** run `alembic downgrade base` on a production database without a
reviewed migration plan and a tested backup.

---

## Rolling back a deployment

```bash
# On the deployment server:
export APP_VERSION=<previous-version-tag>
docker compose \
  -f infrastructure/docker-compose.yml \
  -f infrastructure/docker-compose.prod.yml \
  up -d
```

If the rollback involves a database migration downgrade, restore from backup
rather than running destructive downgrade commands.

---

## Monitoring

See docs/OPERATIONS.md for log access, metrics, and alerting.
