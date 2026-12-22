# TrialBridge Quality Metrics Definitions (Phase 09)

All metrics are computed deterministically by `apps/api/app/services/evaluation_metrics.py` from actual run outputs stored in `eval/latest_report.json`.

## Retrieval Metrics

- **Precision@K:** Fraction of top-K retrieved trials that have relevance grade > 0.
- **Recall@K:** Fraction of all relevant trials captured in the top-K list.
- **MRR (Mean Reciprocal Rank):** Average of `1 / rank` of the first relevant trial per query.
- **NDCG@K:** Normalized Discounted Cumulative Gain using graded relevance (`0–3`), compared against the ideal ordering.
- **Hybrid Regressions:** Any query where `hybrid_ndcg < max(bm25_ndcg, semantic_ndcg)` is explicitly surfaced instead of hidden.

## Extraction & Matching Metrics

- **Extraction Category Accuracy:** Exact match rate against reviewed reference categories (`AGE`, `LABORATORY`, `TEMPORAL`, `UNPARSED`, etc.).
- **Per-class Precision, Recall, F1:** Computed separately for `MATCH`, `DOES_NOT_MATCH`, and `UNKNOWN`.
- **UNKNOWN Rate:** Fraction of cases conservatively returning `UNKNOWN` when evidence is missing, incompatible, or outdated.
- **False-Positive MATCH Rate:** Fraction of non-`MATCH` ground-truth cases wrongly predicted as `MATCH`. Tracked independently because false positives carry higher clinical risk than conservative `UNKNOWN` outcomes.
