# TrialBridge — Phase 21 Performance Report

**Date:** 2026-12-23  
**Environment:** Local Windows machine, Python 3.14, isolated temporary SQLite DB, FastAPI `TestClient` (25 requests per endpoint, rate limiter disabled). *Not a live Render/PostgreSQL load test.*

| Endpoint | HTTP | Mean (ms) | p50 (ms) | p95 (ms) |
|---|---:|---:|---:|---:|
| `/health/live` | `200` | `17.46` | `15.79` | `27.56` |
| `/health/ready` | `200` | `28.97` | `22.99` | `56.29` |
| `/api/v1/trials` | `200` | `23.99` | `11.06` | `16.54` |
| `/api/v1/sites` | `200` | `30.02` | `26.68` | `39.06` |
| `/api/v1/registries/status` | `200` | `21.67` | `20.90` | `24.38` |
| `/api/v1/evaluation/latest` | `200` | `5.71` | `5.61` | `6.66` |

> No live load test was run against ClinicalTrials.gov or external registries.
