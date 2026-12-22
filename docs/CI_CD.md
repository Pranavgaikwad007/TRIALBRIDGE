# TrialBridge — CI/CD Reference

TrialBridge uses two GitHub Actions workflows:

| File | Trigger | Purpose |
|------|---------|---------|
| `.github/workflows/ci.yml` | Push to `main`, pull requests | Lint, tests, type checks, build validation |
| `.github/workflows/deploy.yml` | Semver tag push, manual dispatch | Build images, push to ghcr.io, deploy |

---

## CI workflow (ci.yml)

Runs on every pull request and push to `main`.

### Backend job

1. Install Python 3.12 dependencies (cached by pip lockfile)
2. Ruff lint (`ruff check`)
3. Ruff format check (`ruff format --check`)
4. Alembic migration validation against SQLite
5. Pytest suite
6. `pip-audit` dependency vulnerability scan

### Frontend job

1. Install Node 20 dependencies (`npm ci`, cached)
2. TypeScript type check (`tsc --noEmit`)
3. ESLint lint
4. Vitest unit tests
5. Next.js production build
6. `npm audit` vulnerability scan

### Docker build validation

Runs on pull requests only (not on merge to `main`; that is handled by the
deploy workflow). Builds both images to confirm the Dockerfiles are valid.
Uses GitHub Actions layer cache (`type=gha`) to keep build times short.

---

## Deploy workflow (deploy.yml)

### Triggers

- **Tag push** (`v*.*.*`): automatically deploys to staging, then waits for
  manual approval (GitHub environment protection rule) before deploying to
  production.
- **Manual dispatch**: selects staging or production via a dropdown. Requires
  the CI job to pass first.

### Steps

1. **CI gate:** Calls the CI workflow as a reusable workflow. The deploy cannot
   proceed if CI fails.
2. **Build and push:** Builds versioned and `latest` images for both the API and
   web service. Pushes to `ghcr.io/pranavgaikwad007/trialbridge-{api,web}`.
3. **Deploy to staging:** SSH into the staging server, pull the new images, and
   restart containers with `docker compose up -d --remove-orphans`. Verifies
   `GET /health/live` returns 200 (12 retries × 10 s = 2-minute window).
4. **Deploy to production:** Identical to staging deployment. Requires manual
   approval via the `production` GitHub environment. Verifies both
   `/health/live` and `/health/ready`.

### Image versioning

| Ref | Image tag |
|-----|-----------|
| Tag `v1.2.3` | `ghcr.io/.../trialbridge-api:1.2.3` and `:latest` |
| Manual dispatch | `sha-<short-sha>` |

---

## GitHub Secrets required

Configure these in **Settings → Secrets and variables → Actions**.

### Repository-level secrets (available to all environments)

| Secret | Used for |
|--------|---------|
| `GITHUB_TOKEN` | Auto-provided. Used to push to ghcr.io |

### `staging` environment secrets

| Secret | Description |
|--------|------------|
| `STAGING_DEPLOY_HOST` | Staging server IP or hostname |
| `STAGING_DEPLOY_USER` | SSH username (e.g. `ubuntu`) |
| `STAGING_DEPLOY_SSH_KEY` | Private SSH key (RSA or ED25519) |
| `STAGING_URL` | Public HTTPS URL of the staging deployment |

### `production` environment secrets

| Secret | Description |
|--------|------------|
| `PROD_DEPLOY_HOST` | Production server IP or hostname |
| `PROD_DEPLOY_USER` | SSH username |
| `PROD_DEPLOY_SSH_KEY` | Private SSH key |
| `PRODUCTION_URL` | Public HTTPS URL of the production deployment |

---

## Security controls

- All third-party actions are pinned to full commit SHAs, not floating tags.
- `permissions: contents: read` limits the GITHUB_TOKEN scope.
- Secrets are injected as environment variables and never echoed in logs.
- The `production` environment requires at least one manual approver.
- Pull requests from forks trigger CI only — they cannot trigger deployments
  and do not receive access to environment secrets.

---

## Adding a new registry to the pipeline

Existing tests run automatically. To add integration tests for a new registry
connector, add test files to `apps/api/tests/` following the existing pattern
in `tests/integrations/` and they will be picked up by pytest automatically.
