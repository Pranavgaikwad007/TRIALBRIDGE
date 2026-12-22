"""Tests for the configurable embedding engine (no real model download)."""

from __future__ import annotations

import sys

import pytest
from app.core.config import Settings
from app.services.embedding_service import (
    DETERMINISTIC_PROVIDER,
    DeterministicEmbeddingModel,
    EmbeddingUnavailableError,
    SentenceTransformerEmbeddingModel,
    build_embedding_model,
    clear_embedding_model_cache,
    get_embedding_model,
)


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {"app_env": "test", "database_url": "sqlite:///:memory:"}
    base.update(overrides)
    return Settings(**base)


def test_deterministic_embedder_is_reproducible_and_normalised() -> None:
    model = DeterministicEmbeddingModel(dimension=64)
    first = model.encode(["type 2 diabetes mellitus"])[0]
    second = model.encode(["type 2 diabetes mellitus"])[0]
    assert first == second
    assert len(first) == 64
    norm = sum(value * value for value in first) ** 0.5
    assert norm == pytest.approx(1.0)


def test_deterministic_embedder_reflects_lexical_overlap_only() -> None:
    model = DeterministicEmbeddingModel(dimension=256)
    vectors = model.encode(
        ["diabetes mellitus", "diabetes mellitus treatment", "oncology carcinoma"]
    )
    overlap = sum(a * b for a, b in zip(vectors[0], vectors[1], strict=False))
    unrelated = sum(a * b for a, b in zip(vectors[0], vectors[2], strict=False))
    # The deterministic model captures token overlap, not medical meaning.
    assert overlap > unrelated


def test_auto_provider_falls_back_to_deterministic_when_model_unavailable(monkeypatch) -> None:
    def _boom(*args: object, **kwargs: object) -> None:
        raise EmbeddingUnavailableError("simulated: sentence-transformers unavailable")

    monkeypatch.setattr("app.services.embedding_service.SentenceTransformerEmbeddingModel", _boom)
    model = build_embedding_model(_settings(embedding_provider="auto"))
    assert model.info.provider == DETERMINISTIC_PROVIDER


def test_explicit_sentence_transformers_provider_surfaces_failure(monkeypatch) -> None:
    def _boom(*args: object, **kwargs: object) -> None:
        raise EmbeddingUnavailableError("simulated: sentence-transformers unavailable")

    monkeypatch.setattr("app.services.embedding_service.SentenceTransformerEmbeddingModel", _boom)
    with pytest.raises(EmbeddingUnavailableError):
        build_embedding_model(_settings(embedding_provider="sentence_transformers"))


def test_sentence_transformer_model_reports_missing_dependency(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(EmbeddingUnavailableError):
        SentenceTransformerEmbeddingModel("some-unsupported-model")


def test_get_embedding_model_is_cached_per_configuration() -> None:
    clear_embedding_model_cache()
    settings = _settings(embedding_provider="deterministic")
    first = get_embedding_model(settings)
    assert first is get_embedding_model(settings)
    clear_embedding_model_cache()
    assert first is not get_embedding_model(settings)
