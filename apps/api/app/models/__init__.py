"""Export SQLAlchemy models so Alembic metadata discovery sees every table."""

from app.models.base import Base
from app.models.enums import (
    HospitalAvailabilityStatus,
    RecruitmentStatus,
    RegistryCode,
    RegistryIntegrationStatus,
    SyncRunStatus,
)
from app.models.registry_sync import RegistrySource, SyncFailure, SyncRun
from app.models.trial import Trial, TrialLocation, TrialStatusHistory

__all__ = [
    "Base",
    "HospitalAvailabilityStatus",
    "RecruitmentStatus",
    "RegistryCode",
    "RegistryIntegrationStatus",
    "RegistrySource",
    "SyncFailure",
    "SyncRun",
    "SyncRunStatus",
    "Trial",
    "TrialLocation",
    "TrialStatusHistory",
]
