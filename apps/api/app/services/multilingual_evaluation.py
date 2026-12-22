"""Ranking metrics for independently judged multilingual retrieval runs."""

import math
from collections.abc import Sequence


def ranking_metrics(ranked: Sequence[str], relevant: set[str], k: int) -> dict[str, float]:
    if k < 1:
        raise ValueError("k must be positive")
    unique = list(dict.fromkeys(ranked))[:k]
    hits = [i for i, item in enumerate(unique, 1) if item in relevant]
    dcg = sum(1 / math.log2(i + 1) for i in hits)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return {
        "precision_at_k": len(hits) / k,
        "recall_at_k": len(hits) / len(relevant) if relevant else 0.0,
        "mrr": 1 / hits[0] if hits else 0.0,
        "ndcg": dcg / ideal if ideal else 0.0,
    }
