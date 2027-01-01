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

    # ------------------------------------------------------------------
    # Hybrid search: BM25 keyword retrieval
    # ------------------------------------------------------------------
    # Dependency-free Okapi BM25 over the same trial documents used for the
    # semantic index. The keyword index is a derived, rebuildable index; the
    # authoritative trial data always remains in PostgreSQL.
    bm25_enabled: bool = True
    # BM25 term-frequency saturation (k1) and length-normalisation (b) parameters.
    bm25_k1: float = Field(default=1.5, gt=0.0, le=10.0)
    bm25_b: float = Field(default=0.75, ge=0.0, le=1.0)

    # ------------------------------------------------------------------
    # Hybrid search: Reciprocal Rank Fusion and ranking signals
    # ------------------------------------------------------------------
    hybrid_search_enabled: bool = True
    hybrid_search_default_limit: int = Field(default=10, ge=1, le=100)
    hybrid_search_max_limit: int = Field(default=50, ge=1, le=200)
    # Retrieve more candidates than requested from each retriever before fusion.
    hybrid_candidate_multiplier: int = Field(default=4, ge=1, le=20)
    # RRF smoothing constant k in RRF(d) = sum 1 / (k + rank_i(d)).
    hybrid_rrf_k: int = Field(default=60, ge=1, le=1000)
    # Component weights applied to each retriever's RRF contribution.
    hybrid_bm25_weight: float = Field(default=1.0, ge=0.0, le=10.0)
    hybrid_semantic_weight: float = Field(default=1.0, ge=0.0, le=10.0)

    # Optional, configurable ranking signals. Signals only refine *retrieval*
    # relevance; they are NEVER a clinical eligibility or suitability judgement.
    hybrid_signals_enabled: bool = True
    hybrid_signal_condition_weight: float = Field(default=0.4, ge=0.0, le=5.0)
    hybrid_signal_title_weight: float = Field(default=0.3, ge=0.0, le=5.0)
    hybrid_signal_intervention_weight: float = Field(default=0.2, ge=0.0, le=5.0)
    # Registry recruitment status is a deliberately weak, opt-in signal. It
    # reflects the registry record only and NEVER confirms that a hospital site
    # has an open slot, so it is disabled (weight 0) by default.
    hybrid_signal_recruitment_status_weight: float = Field(default=0.0, ge=0.0, le=5.0)
    hybrid_signal_geography_weight: float = Field(default=0.2, ge=0.0, le=5.0)
    hybrid_signal_freshness_weight: float = Field(default=0.1, ge=0.0, le=5.0)

    # ------------------------------------------------------------------
    # Patient eligibility intelligence (Phase 05)
    # ------------------------------------------------------------------
    # Master switch for the patient matching endpoints.
    matching_enabled: bool = True
    # Patient-related endpoints are protected by a dedicated data-access key,
    # separate from the administrative key, so patient data access can be scoped
    # independently (least privilege).
    patient_data_api_key: str | None = None
    # Allows unauthenticated patient-data access ONLY when APP_ENV=development.
    # Fails closed otherwise. Never enable outside local development.
    patient_allow_dev_open: bool = False
    # How many relevant trials (from hybrid search) are evaluated per match run.
    matching_trial_limit: int = Field(default=5, ge=1, le=50)
    matching_max_trial_limit: int = Field(default=20, ge=1, le=100)
    # Structured eligibility-criteria extraction.
    eligibility_extraction_enabled: bool = True
    # Minimum rule-based confidence for a criterion to be treated as structured.
    # Below this threshold the criterion is preserved but marked "requires review"
    # and evaluates to UNKNOWN rather than being force-fit into a wrong structure.
    eligibility_min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    # Optional LLM-assisted interpretation of complex natural-language criteria.
    # Disabled by default: deterministic rule-based extraction handles simple,
    # clearly structured criteria, and everything else stays UNKNOWN / review.
    eligibility_llm_enabled: bool = False
    eligibility_llm_provider: Literal["none", "openai_compatible"] = "none"
    eligibility_llm_model: str | None = None
    eligibility_llm_api_key: str | None = None
    eligibility_llm_base_url: str | None = None
    eligibility_llm_timeout_seconds: float = Field(default=30.0, gt=0)
    # Hard cap so a single trial can never trigger an unbounded number of LLM calls.
    eligibility_llm_max_criteria: int = Field(default=20, ge=0, le=200)
    # Maximum number of medical facts accepted on a single patient profile.
    patient_profile_max_facts: int = Field(default=500, ge=1, le=5000)

    # ------------------------------------------------------------------
    # Geolocation & research-centre discovery (Phase 07)
    # ------------------------------------------------------------------
    # Distance-based discovery. Radii are always in kilometres in API responses.
    site_default_search_radius_km: float = Field(default=50.0, gt=0)
    site_max_search_radius_km: float = Field(default=500.0, gt=0)
    site_nearby_default_limit: int = Field(default=20, ge=1, le=200)
    site_nearby_max_limit: int = Field(default=100, ge=1, le=500)

    # Geocoding provider. DISABLED by default: no research-centre address is sent
    # to a third party and no coordinate is ever invented. "nominatim" uses
    # OpenStreetMap Nominatim and requires the provider's attribution/usage terms
    # to be respected (a descriptive User-Agent and <= 1 request/second).
    geocoding_enabled: bool = False
    geocoding_provider: Literal["none", "nominatim"] = "none"
    geocoding_base_url: str = "https://nominatim.openstreetmap.org"
    geocoding_user_agent: str = (
        "TrialBridge/0.1.0 (https://github.com/Pranavgaikwad007/TRIALBRIDGE)"
    )
    geocoding_timeout_seconds: float = Field(default=10.0, gt=0)
    geocoding_min_interval_seconds: float = Field(default=1.0, ge=0)
    geocoding_cache_enabled: bool = True

    # Location-aware hybrid search. The distance ranking signal is OPT-IN
    # (weight 0 by default) so proximity can never override clinical/retrieval
    # relevance; the geography filter remains an explicit user constraint.
    hybrid_signal_distance_weight: float = Field(default=0.0, ge=0.0, le=5.0)
    # Age (days) after which a site record's verification is considered STALE.
    site_verification_stale_days: int = Field(default=365, ge=1)

    # ------------------------------------------------------------------
    # Authentication, authorization, privacy & security (Phase 08)
    # ------------------------------------------------------------------
    auth_jwt_secret: str | None = None
    auth_jwt_issuer: str = "trialbridge"
    auth_access_token_minutes: int = Field(default=15, ge=1, le=60)
    auth_refresh_token_days: int = Field(default=14, ge=1, le=90)
    auth_password_reset_minutes: int = Field(default=30, ge=5, le=120)
    auth_email_verification_hours: int = Field(default=24, ge=1, le=168)
    auth_max_failed_logins: int = Field(default=5, ge=3, le=20)
    auth_lockout_minutes: int = Field(default=15, ge=1, le=120)
    auth_cookie_secure: bool | None = None
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    # Optional Fernet key for encrypting sensitive fields at rest.
    field_encryption_key: str | None = None
    # Rate limiting & request size limits.
    rate_limit_enabled: bool = True
    rate_limit_backend: Literal["memory", "redis"] = "memory"
    redis_url: str | None = None
    rate_limit_fail_open: bool = False
    auth_rate_limit_requests: int = Field(default=30, ge=1, le=1000)
    auth_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    max_request_body_bytes: int = Field(default=2 * 1024 * 1024, ge=1024)
    # Allow returning reset/verification tokens ONLY in development/test for local verification.
    auth_expose_dev_tokens: bool = False

    # ------------------------------------------------------------------
    # Transactional email (Phase 15)
    # ------------------------------------------------------------------
    email_provider: Literal["disabled", "console", "smtp"] = "disabled"
    email_from_address: str = "no-reply@trialbridge.local"
    email_from_name: str = "TrialBridge"
    frontend_base_url: str = "http://localhost:3000"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    smtp_timeout_seconds: float = Field(default=10.0, gt=0)
    email_max_retries: int = Field(default=2, ge=0, le=5)

    # ------------------------------------------------------------------
    # Observability & error tracking (Phase 18)
    # ------------------------------------------------------------------
    error_tracking_provider: Literal["disabled", "sentry"] = "disabled"
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    log_json_format: bool = True
    git_commit_sha: str | None = None

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: object) -> str:
        """Normalize Render/Heroku postgres:// URLs to SQLAlchemy psycopg v3 format."""
        raw = str(value).strip() if value is not None else ""
        if raw.startswith("postgres://"):
            return "postgresql+psycopg://" + raw[len("postgres://") :]
        if raw.startswith("postgresql://"):
            return "postgresql+psycopg://" + raw[len("postgresql://") :]
        return raw

    @field_validator(
        "sync_alert_webhook_url",
        "embedding_model_version",
        "embedding_cache_dir",
        "eligibility_llm_model",
        "eligibility_llm_base_url",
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

    @field_validator(
        "admin_api_key",
        "patient_data_api_key",
        "eligibility_llm_api_key",
        "auth_jwt_secret",
        "field_encryption_key",
        "redis_url",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        mode="before",
    )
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
    def is_deployed(self) -> bool:
        return self.app_env in ("production", "staging")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


def _validate_production_secrets(settings: Settings) -> None:
    """Refuse to start in production when critical secrets are missing or insecure."""
    if settings.app_env not in ("production", "staging"):
        return

    errors: list[str] = []

    if not settings.auth_jwt_secret:
        errors.append("AUTH_JWT_SECRET is required in production/staging")
    elif len(settings.auth_jwt_secret) < 32:
        errors.append("AUTH_JWT_SECRET must be at least 32 characters in production/staging")

    if "trialbridge_dev_password" in settings.database_url:
        errors.append(
            "DATABASE_URL must not use the default development password in production/staging"
        )

    if not settings.admin_api_key:
        errors.append("ADMIN_API_KEY is required in production/staging")

    if not settings.patient_data_api_key:
        errors.append("PATIENT_DATA_API_KEY is required in production/staging")

    if settings.admin_allow_dev_open:
        errors.append("ADMIN_ALLOW_DEV_OPEN must be false in production/staging")

    if settings.patient_allow_dev_open:
        errors.append("PATIENT_ALLOW_DEV_OPEN must be false in production/staging")

    if settings.debug:
        errors.append("DEBUG must be false in production/staging")

    if settings.cors_origins == ["*"] or "*" in settings.cors_origins:
        errors.append("CORS_ORIGINS must not contain '*' in production/staging")

    if settings.auth_expose_dev_tokens:
        errors.append("AUTH_EXPOSE_DEV_TOKENS must be false in production/staging")

    if errors:
        bullet_list = "\n  - ".join(errors)
        raise RuntimeError(
            f"TrialBridge cannot start: {len(errors)} required configuration "
            f"value(s) are missing or unsafe for {settings.app_env}:\n  - {bullet_list}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance, with production safety checks."""
    settings = Settings()
    _validate_production_secrets(settings)
    return settings
