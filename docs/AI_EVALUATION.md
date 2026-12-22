# TrialBridge AI Evaluation Framework (Phase 09)

> **Not clinical validation.** These evaluations use a small synthetic dataset solely to measure reproducible software behavior. They do **not** establish clinical validity, medical accuracy, or diagnostic safety.

## Dataset Construction

`eval/dataset_v1.json` (version `1.0.0`) contains purely synthetic fixtures:
- **6 trials** spanning diabetes, oncology, hypertension, lung cancer, asthma, and chronic kidney disease.
- **8 search queries** covering exact terminology, abbreviations (`t2dm`), natural language, synonyms (`nsclc`), multi-condition, location-specific, and phase-specific categories with graded relevance (`0–3`).
- **6 extraction cases** covering age ranges, numeric lab thresholds, temporal exclusion, nested exceptions, and ambiguous investigator-discretion clauses.
- **8 matching cases** covering in-range, out-of-range, missing age, valid lab threshold, incompatible unit, outdated lab, missing exclusion condition, and active exclusion condition.

## Reproducibility

```bash
python scripts/run_evaluation.py --k 3 --output eval/latest_report.json
```

Every run records the exact timestamp, dataset version, embedding provider/model/dimension, BM25 `k1`/`b`, RRF `k`, extraction version, latency measurements, and every query where hybrid retrieval scored lower than a single channel.

## Internal Dashboard

`GET /api/v1/evaluation/latest` serves `eval/latest_report.json` verbatim (returning HTTP 404 if no report exists — never fabricating numbers). The UI view at `/app/evaluation` renders those measured values alongside a prominent small-dataset warning.
