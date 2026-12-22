"""Dependency-free, deterministic in-process Okapi BM25 keyword index.

Implements the standard Okapi BM25 ranking function:

    score(q, d) = Σ_t idf(t) · (tf(t, d) · (k1 + 1))
                          / (tf(t, d) + k1 · (1 - b + b · |d| / avgdl))

    idf(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))

where ``N`` is the number of documents, ``df(t)`` the document frequency of term
``t``, ``tf(t, d)`` its frequency in document ``d``, ``|d|`` the document length
and ``avgdl`` the mean document length. ``k1`` (term-frequency saturation) and
``b`` (length normalisation) are configurable.

This mirrors the role of the ``rank_bm25`` library but is implemented in pure
Python so the keyword index needs **no third-party dependency and no model
download**, keeping automated tests fully offline and deterministic. The index is
a derived, rebuildable structure keyed by stable document id.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from typing import Any

from app.integrations.bm25.base import BM25Document, BM25Hit
from app.integrations.bm25.tokenizer import tokenize


def _matches(metadata: dict[str, Any], where: dict[str, Any] | None) -> bool:
    if not where:
        return True
    return all(metadata.get(key) == value for key, value in where.items())


class InMemoryBM25Index:
    """Deterministic Okapi BM25 index backed by Python dictionaries."""

    def __init__(self, *, k1: float = 1.5, b: float = 0.75) -> None:
        if k1 <= 0.0:
            raise ValueError("k1 must be greater than 0")
        if not 0.0 <= b <= 1.0:
            raise ValueError("b must be between 0 and 1")
        self._k1 = k1
        self._b = b
        self._tokens: dict[str, list[str]] = {}
        self._trial_id: dict[str, str] = {}
        self._metadata: dict[str, dict[str, Any]] = {}
        self._dirty = True
        self._df: Counter[str] = Counter()
        self._doc_len: dict[str, int] = {}
        self._avgdl = 0.0

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------
    def index(self, documents: Sequence[BM25Document]) -> int:
        written = 0
        for document in documents:
            self._tokens[document.id] = tokenize(document.text)
            self._trial_id[document.id] = document.trial_id
            self._metadata[document.id] = dict(document.metadata)
            written += 1
        if written:
            self._dirty = True
        return written

    def delete(self, ids: Sequence[str]) -> int:
        removed = 0
        for document_id in ids:
            if document_id in self._tokens:
                del self._tokens[document_id]
                self._trial_id.pop(document_id, None)
                self._metadata.pop(document_id, None)
                removed += 1
        if removed:
            self._dirty = True
        return removed

    def reset(self) -> None:
        self._tokens.clear()
        self._trial_id.clear()
        self._metadata.clear()
        self._dirty = True

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def list_ids(self) -> list[str]:
        return list(self._tokens.keys())

    def count(self) -> int:
        return len(self._tokens)

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------
    def _refresh_stats(self) -> None:
        if not self._dirty:
            return
        self._df = Counter()
        self._doc_len = {}
        for document_id, tokens in self._tokens.items():
            self._doc_len[document_id] = len(tokens)
            for term in set(tokens):
                self._df[term] += 1
        total = sum(self._doc_len.values())
        self._avgdl = (total / len(self._doc_len)) if self._doc_len else 0.0
        self._dirty = False

    def _idf(self, term: str, total: int) -> float:
        df = self._df.get(term, 0)
        return math.log(1.0 + (total - df + 0.5) / (df + 0.5))

    def query(
        self,
        text: str,
        *,
        limit: int,
        where: dict[str, Any] | None = None,
    ) -> list[BM25Hit]:
        query_terms = tokenize(text)
        if not query_terms or not self._tokens:
            return []
        self._refresh_stats()
        total = len(self._tokens)
        avgdl = self._avgdl or 1.0

        hits: list[BM25Hit] = []
        for document_id, tokens in self._tokens.items():
            metadata = self._metadata.get(document_id, {})
            if not _matches(metadata, where):
                continue
            length = self._doc_len.get(document_id, 0)
            counts = Counter(tokens)
            score = 0.0
            for term in set(query_terms):
                tf = counts.get(term, 0)
                if tf == 0:
                    continue
                idf = self._idf(term, total)
                numerator = tf * (self._k1 + 1.0)
                denominator = tf + self._k1 * (1.0 - self._b + self._b * (length / avgdl))
                score += idf * (numerator / denominator)
            if score > 0.0:
                hits.append(
                    BM25Hit(
                        id=document_id,
                        trial_id=self._trial_id.get(document_id, ""),
                        score=score,
                        metadata=metadata,
                    )
                )

        hits.sort(key=lambda hit: (-hit.score, hit.id))
        return hits[:limit]


__all__ = ["InMemoryBM25Index"]
