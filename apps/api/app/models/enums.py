"""Domain enumerations for clinical trial registries and statuses."""

from __future__ import annotations

from enum import StrEnum


class RegistryCode(StrEnum):
    """Supported and planned clinical trial registry identifiers."""

    CLINICALTRIALS_GOV = "clinicaltrials_gov"
    CTRI = "ctri"
    WHO_ICTRP = "who_ictrp"


class RecruitmentStatus(StrEnum):
    """Official ClinicalTrials.gov overall recruitment statuses.

    Important: ACTIVE_NOT_RECRUITING is strictly distinct from RECRUITING.
    """

    NOT_YET_RECRUITING = "NOT_YET_RECRUITING"
    RECRUITING = "RECRUITING"
    ENROLLING_BY_INVITATION = "ENROLLING_BY_INVITATION"
    ACTIVE_NOT_RECRUITING = "ACTIVE_NOT_RECRUITING"
    COMPLETED = "COMPLETED"
    SUSPENDED = "SUSPENDED"
    TERMINATED = "TERMINATED"
    WITHDRAWN = "WITHDRAWN"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def from_raw(cls, raw_status: str | None) -> RecruitmentStatus:
        """Map a raw registry status string to a normalized enum value.

        Unrecognized or missing statuses safely map to UNKNOWN rather than
        fabricating an active/recruiting state.
        """
        if not raw_status:
            return cls.UNKNOWN
        normalized = raw_status.strip().upper().replace(" ", "_").replace("-", "_")
        if normalized in cls._value2member_map_:
            return cls(normalized)
        # ClinicalTrials.gov v1/legacy aliases occasionally seen in secondary data
        legacy_aliases: dict[str, RecruitmentStatus] = {
            "AVAILABLE": cls.UNKNOWN,
            "NO_LONGER_AVAILABLE": cls.UNKNOWN,
            "TEMPORARILY_NOT_AVAILABLE": cls.SUSPENDED,
            "APPROVED_FOR_MARKETING": cls.UNKNOWN,
            "WITHHELD": cls.UNKNOWN,
            "UNKNOWN_STATUS": cls.UNKNOWN,
        }
        return legacy_aliases.get(normalized, cls.UNKNOWN)


class HospitalAvailabilityStatus(StrEnum):
    """Actual hospital-level participant availability status.

    Registry recruitment status MUST NOT be treated as confirmation of live
    hospital-level slot availability. Sites default to UNVERIFIED until
    confirmed by an authorised source.
    """

    UNVERIFIED = "UNVERIFIED"
    CONFIRMED_OPEN = "CONFIRMED_OPEN"
    CONFIRMED_CLOSED = "CONFIRMED_CLOSED"
    WAITLISTED = "WAITLISTED"


class RegistryIntegrationStatus(StrEnum):
    """Operational readiness state of a registry connector."""

    ACTIVE = "ACTIVE"
    PENDING_AUTHORIZED_ACCESS = "PENDING_AUTHORIZED_ACCESS"
    DISABLED = "DISABLED"


class SyncRunStatus(StrEnum):
    """Lifecycle status of an ingestion synchronization run."""

    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS"
    FAILED = "FAILED"


class SyncTrigger(StrEnum):
    """How a synchronization run was initiated."""

    MANUAL = "MANUAL"
    SCHEDULED = "SCHEDULED"
    CLI = "CLI"


class FreshnessStatus(StrEnum):
    """Internal data-freshness classification for a stored trial record.

    These values describe how recently TrialBridge has aligned a record with its
    source registry. They are NOT medical or recruitment statuses and must never
    be presented as participant availability.
    """

    FRESH = "FRESH"
    NEEDS_REVALIDATION = "NEEDS_REVALIDATION"
    STALE = "STALE"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"


class RegistryCapability(StrEnum):
    """Capabilities a registry adapter may or may not support.

    Registries do not share identical capabilities; adapters declare the subset
    they genuinely support so callers never assume a uniform feature set.
    """

    SEARCH_STUDIES = "SEARCH_STUDIES"
    FETCH_STUDY = "FETCH_STUDY"
    SERVER_SIDE_STATUS_FILTER = "SERVER_SIDE_STATUS_FILTER"
    INCREMENTAL_BY_UPDATE_DATE = "INCREMENTAL_BY_UPDATE_DATE"
    SORT_BY_UPDATE_DATE = "SORT_BY_UPDATE_DATE"
    BULK_EXPORT = "BULK_EXPORT"
    CROSS_REGISTRY_LINKING = "CROSS_REGISTRY_LINKING"


class DocumentVariant(StrEnum):
    """Independent searchable representations of a single trial.

    A trial is indexed as several focused documents rather than one unstructured
    blob, so semantically different queries (topic vs. eligibility) match the
    most relevant facet.
    """

    OVERVIEW = "OVERVIEW"
    CONDITIONS_INTERVENTIONS = "CONDITIONS_INTERVENTIONS"
    ELIGIBILITY = "ELIGIBILITY"


class IndexRecordStatus(StrEnum):
    """Lifecycle status of one indexed trial document.

    These describe the semantic-index health of a vector, NOT the recruitment or
    clinical status of the underlying trial.
    """

    INDEXED = "INDEXED"
    FAILED = "FAILED"
    STALE = "STALE"


class IndexRunStatus(StrEnum):
    """Lifecycle status of a semantic indexing run."""

    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS"
    FAILED = "FAILED"
