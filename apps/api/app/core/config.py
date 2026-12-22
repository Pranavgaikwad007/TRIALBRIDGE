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
