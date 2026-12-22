"""Export SQLAlchemy models so Alembic metadata discovery sees every table."""

from app.models.base import Base
from app.models.enums import (
    FreshnessStatus,
    HospitalAvailabilityStatus,
    RecruitmentStatus,
    RegistryCapability,
    RegistryCode,
    RegistryIntegrationStatus,
    SyncRunStatus,
    SyncTrigger,
)
from app.models.registry_sync import RegistrySource, SyncFailure, SyncRun
from app.models.trial import Trial, TrialLocation, TrialStatusHistory
from app.models.trial_intelligence import (
    TrialChangeHistory,
    TrialSiteVerification,
    TrialSource,
)

__all__ = [
    "Base",
    "FreshnessStatus",
    "HospitalAvailabilityStatus",
    "RecruitmentStatus",
    "RegistryCapability",
    "RegistryCode",
    "RegistryIntegrationStatus",
    "RegistrySource",
    "SyncFailure",
    "SyncRun",
    "SyncRunStatus",
    "SyncTrigger",
    "Trial",
    "TrialChangeHistory",
    "TrialLocation",
    "TrialSiteVerification",
    "TrialSource",
    "TrialStatusHistory",
]
