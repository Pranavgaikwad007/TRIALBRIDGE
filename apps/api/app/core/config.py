"""Environment-based application settings."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "TrialBridge API"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: str = "INFO"

    database_url: str = (
        "postgresql+psycopg://trialbridge:trialbridge_dev_password@localhost:5432/trialbridge"
    )

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    admin_api_key: str | None = None
    admin_allow_dev_open: bool = False

    clinicaltrials_api_base_url: str = "https://clinicaltrials.gov/api/v2"
    clinicaltrials_timeout_seconds: float = Field(default=30.0, gt=0)
    clinicaltrials_max_retries: int = Field(default=3, ge=0, le=10)
    clinicaltrials_retry_backoff_seconds: float = Field(default=1.0, gt=0)
    clinicaltrials_default_page_size: int = Field(default=25, ge=1, le=1000)
    clinicaltrials_max_studies_per_sync: int = Field(default=100, ge=1, le=5000)
    clinicaltrials_user_agent: str = (
        "TrialBridge/0.1.0 (https://github.com/Pranavgaikwad007/TRIALBRIDGE)"
    )
    # Safety overlap (in days) subtracted from the incremental watermark so a
    # record updated around the previous run boundary is not missed.
    clinicaltrials_incremental_overlap_days: int = Field(default=1, ge=0, le=30)

    # Internal data-freshness thresholds (days since registry last update).
    freshness_fresh_days: int = Field(default=30, ge=1)
    freshness_revalidation_days: int = Field(default=120, ge=1)

    # Background synchronization scheduler.
    sync_scheduler_enabled: bool = False
    sync_scheduler_timezone: str = "UTC"
    sync_registry_schedules: dict[str, str] = Field(
        default_factory=lambda: {"clinicaltrials_gov": "0 3 * * *"}
    )
    sync_default_max_studies: int = Field(default=200, ge=1, le=5000)
    sync_default_max_pages: int = Field(default=10, ge=1, le=200)
    sync_default_page_size: int = Field(default=100, ge=1, le=1000)
    sync_retry_attempts: int = Field(default=3, ge=0, le=10)
    sync_retry_backoff_seconds: float = Field(default=30.0, ge=0)
    sync_alert_webhook_url: str | None = None

    # ------------------------------------------------------------------
    # Semantic search: embedding engine
    # ------------------------------------------------------------------
    # "auto" tries Sentence Transformers and falls back to the dependency-free
    # deterministic model when it (or the model weights) is unavailable.
    embedding_provider: Literal["auto", "sentence_transformers", "deterministic"] = "auto"
    # Lightweight baseline by default. This model is NOT medically validated and
    # is chosen only as a replaceable local-development starting point.
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_model_version: str | None = None
    embedding_device: str = "cpu"
    embedding_batch_size: int = Field(default=32, ge=1, le=512)
    embedding_normalize: bool = True
    embedding_cache_dir: str | None = None
    embedding_trust_remote_code: bool = False
    # Dimension used only by the dependency-free deterministic fallback model.
    deterministic_embedding_dimension: int = Field(default=256, ge=8, le=4096)

    # ------------------------------------------------------------------
    # Semantic search: ChromaDB vector store
    # ------------------------------------------------------------------
    semantic_search_enabled: bool = True
    # "auto" uses ChromaDB and falls back to an in-process store when unavailable.
    vector_store_provider: Literal["auto", "chroma", "memory"] = "auto"
    chroma_persist_directory: str = "./.chroma"
    chroma_collection_name: str = "trialbridge_trials"
    semantic_search_default_limit: int = Field(default=10, ge=1, le=100)
    semantic_search_max_limit: int = Field(default=50, ge=1, le=200)
    # Retrieve more candidates than requested before metadata filtering so that
    # post-filtering still returns a useful number of results.
    semantic_search_candidate_multiplier: int = Field(default=4, ge=1, le=20)
    # Index trials opportunistically as they are ingested during registry sync.
    semantic_index_on_sync: bool = False
    semantic_reindex_batch_size: int = Field(default=100, ge=1, le=1000)

    @field_validator(
        "sync_alert_webhook_url",
        "embedding_model_version",
        "embedding_cache_dir",
        mode="before",
    )
    @classmethod
    def empty_url_to_none(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("sync_registry_schedules", mode="before")
    @classmethod
    def parse_registry_schedules(cls, value: object) -> dict[str, str]:
        """Parse a JSON object or comma-separated registry=cron mapping."""
        if value is None:
            return {}
        if isinstance(value, dict):
            return {str(k).strip(): str(v).strip() for k, v in value.items() if str(v).strip()}
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return {}
            if stripped.startswith("{"):
                parsed = json.loads(stripped)
                if isinstance(parsed, dict):
                    return {
                        str(k).strip(): str(v).strip()
                        for k, v in parsed.items()
                        if str(v).strip()
                    }
                return {}
            schedules: dict[str, str] = {}
            for pair in stripped.split(","):
                if "=" in pair:
                    key, _, cron = pair.partition("=")
                    if key.strip() and cron.strip():
                        schedules[key.strip()] = cron.strip()
            return schedules
        return {}

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    @field_validator("admin_api_key", mode="before")
    @classmethod
    def empty_key_to_none(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
