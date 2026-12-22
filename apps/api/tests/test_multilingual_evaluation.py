import pytest

from app.services.multilingual_evaluation import ranking_metrics


def test_ranking_metrics():
    result = ranking_metrics(["x", "a", "b"], {"a", "b"}, 3)
    assert result["precision_at_k"] == pytest.approx(2 / 3)
    assert result["recall_at_k"] == 1
    assert result["mrr"] == 0.5
    assert 0 < result["ndcg"] < 1
