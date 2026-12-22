"""Domain enumerations for clinical trial registries and statuses."""

from __future__ import annotations

from enum import StrEnum


class RegistryCode(StrEnum):
    """Supported and planned clinical trial registry identifiers."""

    CLINICALTRIALS_GOV = "clinicaltrials_gov"
    CTRI = "ctri"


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
