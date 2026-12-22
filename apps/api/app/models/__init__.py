"""Export SQLAlchemy models so Alembic metadata discovery sees every table."""

from app.models.base import Base
from app.models.enums import (
    DocumentVariant,
    FreshnessStatus,
    HospitalAvailabilityStatus,
    IndexRecordStatus,
    IndexRunStatus,
    RecruitmentStatus,
    RegistryCapability,
    RegistryCode,
    RegistryIntegrationStatus,
    SyncRunStatus,
    SyncTrigger,
)
from app.models.registry_sync import RegistrySource, SyncFailure, SyncRun
from app.models.semantic_index import SemanticIndexRun, TrialIndexRecord
from app.models.trial import Trial, TrialLocation, TrialStatusHistory
from app.models.trial_intelligence import (
    TrialChangeHistory,
    TrialSiteVerification,
    TrialSource,
)

__all__ = [
    "Base",
    "DocumentVariant",
    "FreshnessStatus",
    "HospitalAvailabilityStatus",
    "IndexRecordStatus",
    "IndexRunStatus",
    "RecruitmentStatus",
    "RegistryCapability",
    "RegistryCode",
    "RegistryIntegrationStatus",
    "RegistrySource",
    "SemanticIndexRun",
    "SyncFailure",
    "SyncRun",
    "SyncRunStatus",
    "SyncTrigger",
    "Trial",
    "TrialChangeHistory",
    "TrialIndexRecord",
    "TrialLocation",
    "TrialSiteVerification",
    "TrialSource",
    "TrialStatusHistory",
]
