"""Pure, deterministic information-retrieval and classification evaluation metrics.

All metrics are computed strictly from actual retrieved/predicted outputs and
reviewed ground-truth labels. Zero scores are ever estimated or fabricated.
"""

from __future__ import annotations

import math
from typing import Any, Sequence


def precision_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of top-K retrieved items that are relevant."""
    if k <= 0:
        return 0.0
    top_k = list(retrieved)[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant)
    return hits / k


def recall_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of relevant items found in the top-K retrieved list."""
    if not relevant or k <= 0:
        return 0.0
    top_k = list(retrieved)[:k]
    hits = sum(1 for item in top_k if item in relevant)
    return hits / len(relevant)


def reciprocal_rank(retrieved: Sequence[str], relevant: set[str]) -> float:
    """1 / rank of the first relevant item (1-based), or 0.0 if none found."""
    for idx, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / idx
    return 0.0


def dcg_at_k(retrieved: Sequence[str], grades: dict[str, int], k: int) -> float:
    """Discounted Cumulative Gain using graded relevance (0, 1, 2, 3...)."""
    if k <= 0:
        return 0.0
    score = 0.0
    for idx, item in enumerate(list(retrieved)[:k], start=1):
        rel = grades.get(item, 0)
        if rel > 0:
            score += (2**rel - 1) / math.log2(idx + 1)
    return score


def ndcg_at_k(retrieved: Sequence[str], grades: dict[str, int], k: int) -> float:
    """Normalized Discounted Cumulative Gain at K."""
    ideal_order = [
        item for item, rel in sorted(grades.items(), key=lambda pair: pair[1], reverse=True) if rel > 0
    ]
    idcg = dcg_at_k(ideal_order, grades, k)
    if idcg == 0.0:
        return 0.0
    return dcg_at_k(retrieved, grades, k) / idcg


def aggregate_retrieval_metrics(
    query_results: Sequence[tuple[Sequence[str], dict[str, int]]],
    *,
    k: int = 5,
) -> dict[str, float]:
    """Compute macro-averaged P@K, R@K, MRR, and NDCG@K across evaluated queries."""
    if not query_results:
        return {
            f"precision_at_{k}": 0.0,
            f"recall_at_{k}": 0.0,
            "mrr": 0.0,
            f"ndcg_at_{k}": 0.0,
            "query_count": 0.0,
        }

    p_sum = 0.0
    r_sum = 0.0
    mrr_sum = 0.0
    ndcg_sum = 0.0
    for retrieved, grades in query_results:
        relevant = {doc_id for doc_id, rel in grades.items() if rel > 0}
        p_sum += precision_at_k(retrieved, relevant, k)
        r_sum += recall_at_k(retrieved, relevant, k)
        mrr_sum += reciprocal_rank(retrieved, relevant)
        ndcg_sum += ndcg_at_k(retrieved, grades, k)

    n = len(query_results)
    return {
        f"precision_at_{k}": round(p_sum / n, 4),
        f"recall_at_{k}": round(r_sum / n, 4),
        "mrr": round(mrr_sum / n, 4),
        f"ndcg_at_{k}": round(ndcg_sum / n, 4),
        "query_count": float(n),
    }


def classification_metrics(
    pairs: Sequence[tuple[str, str]],
    labels: Sequence[str],
) -> dict[str, Any]:
    """Compute per-class precision, recall, F1, accuracy, and safety error rates.

    Tracks ``false_positive_match_rate`` separately because asserting MATCH when
    ground truth is DOES_NOT_MATCH or UNKNOWN is more consequential than being
    conservatively UNKNOWN.
    """
    total = len(pairs)
    if total == 0:
        return {
            "total": 0,
            "accuracy": 0.0,
            "unknown_rate": 0.0,
            "false_positive_match_count": 0,
            "false_positive_match_rate": 0.0,
            "per_class": {},
        }

    correct = sum(1 for gold, pred in pairs if gold == pred)
    unknown_preds = sum(1 for _, pred in pairs if pred == "UNKNOWN")
    fp_matches = sum(1 for gold, pred in pairs if pred == "MATCH" and gold != "MATCH")
    non_match_gold = sum(1 for gold, _ in pairs if gold != "MATCH")

    per_class: dict[str, dict[str, float | int]] = {}
    for label in labels:
        tp = sum(1 for gold, pred in pairs if gold == label and pred == label)
        fp = sum(1 for gold, pred in pairs if gold != label and pred == label)
        fn = sum(1 for gold, pred in pairs if gold == label and pred != label)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        per_class[label] = {
            "support": tp + fn,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
        }

    return {
        "total": total,
        "accuracy": round(correct / total, 4),
        "unknown_rate": round(unknown_preds / total, 4),
        "false_positive_match_count": fp_matches,
        "false_positive_match_rate": round(fp_matches / non_match_gold, 4) if non_match_gold else 0.0,
        "per_class": per_class,
    }
