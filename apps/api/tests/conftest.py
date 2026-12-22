"""Shared pytest fixtures using an isolated SQLite database."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from app.core.config import Settings, get_settings
from app.core.database import create_db_engine, get_db
from app.integrations.bm25 import clear_bm25_index_cache
from app.integrations.vector_store import clear_vector_store_cache
from app.main import app
from app.models import Base
from app.services.embedding_service import clear_embedding_model_cache
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture(autouse=True)
def _clear_semantic_caches() -> Generator[None, None, None]:
    """Isolate process-level embedding, vector store and keyword caches per test."""
    clear_embedding_model_cache()
    clear_vector_store_cache()
    clear_bm25_index_cache()
    try:
        yield
    finally:
        clear_embedding_model_cache()
        clear_vector_store_cache()
        clear_bm25_index_cache()


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_trialbridge.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite:///:memory:",
        admin_api_key="test-secret-admin-key",
        admin_allow_dev_open=False,
    )


@pytest.fixture()
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = _override_get_settings
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
