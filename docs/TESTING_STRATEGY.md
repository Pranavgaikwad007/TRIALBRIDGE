# TrialBridge Testing Strategy (Phase 09)

## Test Layers

| Layer | Tool | Scope |
| --- | --- | --- |
| Backend unit & regression | `pytest` (`apps/api/tests/`) | Ingestion, sync, normalization, semantic/BM25/hybrid search, criteria extraction, eligibility evaluation, geolocation, geocoding, auth, RBAC, IDOR, CSRF, rate limiting, audit logging. |
| AI evaluation & safety | `scripts/run_evaluation.py`, `test_ai_evaluation_safety.py` | IR metrics (`P@K`, `R@K`, `MRR`, `NDCG`), classification metrics, false-positive `MATCH` tracking, missing-data `UNKNOWN` invariants, adversarial LLM schema rejection. |
| End-to-end API journey | `test_end_to_end_patient_journey_api` | Register → authenticate → create synthetic profile → read own profile → filter centres → manage consent → logout. |
| Frontend unit & component | `vitest` + Testing Library (`apps/web/src/`) | API client, session store, patient helpers, geo helpers, verification badges, outcome badges, access gate. |
| Migrations & build | Alembic + `tsc` + `next lint` + `next build` | Fresh DB migration chain (`0001` → `0006`), strict TypeScript, ESLint, production Next.js bundle. |

## CI Quality Gates

`.github/workflows/ci.yml` executes backend migrations, pytest, reproducible evaluation, frontend typecheck, lint, unit tests, and production build on every push and pull request to `main`. Large ML model downloads are avoided in CI by using deterministic baseline embedders.
