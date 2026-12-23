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


class SiteVerificationStatus(StrEnum):
    """How well a research-centre (site) record has been verified.

    This describes the *provenance and trustworthiness of the site record itself*
    (that the centre exists and is associated with the study). It is NOT a
    participant-availability signal: a verified site does **not** mean the centre
    currently has an open place. Registry-listed sites are ``REGISTRY_REPORTED``,
    never "confirmed recruiting".

    - UNVERIFIED: the site exists on the trial record but has not been tied back
      to a registry listing or any authoritative source (e.g. derived or entered
      manually without confirmation).
    - REGISTRY_REPORTED: the site was listed by the source registry feed. This is
      the default for ingested sites. It does NOT confirm the centre is enrolling
      now, nor that it participates beyond the registry listing.
    - SOURCE_CONFIRMED: the site was re-confirmed against an authoritative source
      (e.g. the registry's own study/site page) after ingestion.
    - MANUALLY_VERIFIED: an authorised operator confirmed the site through a
      verification workflow (recorded with method, source and timestamp).
    - STALE: the site's verification is outdated and should be re-checked.
    """

    UNVERIFIED = "UNVERIFIED"
    REGISTRY_REPORTED = "REGISTRY_REPORTED"
    SOURCE_CONFIRMED = "SOURCE_CONFIRMED"
    MANUALLY_VERIFIED = "MANUALLY_VERIFIED"
    STALE = "STALE"


class GeocodeStatus(StrEnum):
    """Outcome of attempting to geocode a research-centre address.

    TrialBridge NEVER invents coordinates. When an address cannot be geocoded the
    original address is preserved and the coordinates remain unavailable.
    """

    PENDING = "PENDING"
    OK = "OK"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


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


# ---------------------------------------------------------------------------
# Phase 05: Patient eligibility intelligence
# ---------------------------------------------------------------------------
# NONE of these enumerations express a clinical judgement. They describe the
# *information* a patient profile contains, how a registry criterion was
# interpreted, and how the provided information compares to that criterion.
# Final eligibility is always determined by authorised clinical investigators.


class PatientFactType(StrEnum):
    """Category of a single recorded patient fact."""

    DEMOGRAPHIC = "DEMOGRAPHIC"
    CONDITION = "CONDITION"
    MEDICATION = "MEDICATION"
    TREATMENT = "TREATMENT"
    PROCEDURE = "PROCEDURE"
    LABORATORY = "LABORATORY"
    MEDICAL_HISTORY = "MEDICAL_HISTORY"
    ALLERGY = "ALLERGY"
    OTHER = "OTHER"


class FactSource(StrEnum):
    """Explicit provenance of a patient fact.

    Every medical fact must record where it came from; TrialBridge never treats
    an unstated assumption as a fact.
    """

    SYNTHETIC = "SYNTHETIC"
    PATIENT_REPORTED = "PATIENT_REPORTED"
    CAREGIVER_REPORTED = "CAREGIVER_REPORTED"
    CLINICIAN_RECORD = "CLINICIAN_RECORD"
    LABORATORY_RECORD = "LABORATORY_RECORD"
    DISCHARGE_SUMMARY = "DISCHARGE_SUMMARY"
    OTHER = "OTHER"


class FactConfidence(StrEnum):
    """How reliable a recorded patient fact is believed to be."""

    CERTAIN = "CERTAIN"
    PROBABLE = "PROBABLE"
    UNCERTAIN = "UNCERTAIN"
    UNKNOWN = "UNKNOWN"


class FactStatus(StrEnum):
    """Whether a fact is current, historical, or of unknown temporality."""

    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
    HISTORICAL = "HISTORICAL"
    UNKNOWN = "UNKNOWN"


class CriterionCategory(StrEnum):
    """High-level category of an extracted eligibility criterion."""

    AGE = "AGE"
    SEX = "SEX"
    CONDITION = "CONDITION"
    MEDICATION = "MEDICATION"
    TREATMENT_HISTORY = "TREATMENT_HISTORY"
    LABORATORY = "LABORATORY"
    PROCEDURE = "PROCEDURE"
    TEMPORAL = "TEMPORAL"
    GEOGRAPHY = "GEOGRAPHY"
    OTHER = "OTHER"
    UNPARSED = "UNPARSED"


class CriterionClassification(StrEnum):
    """Whether a criterion must be met (inclusion) or must not be met (exclusion)."""

    INCLUSION = "INCLUSION"
    EXCLUSION = "EXCLUSION"


class CriterionOperator(StrEnum):
    """Comparison operator implied by a structured criterion."""

    GREATER_THAN = "GREATER_THAN"
    GREATER_THAN_OR_EQUAL = "GREATER_THAN_OR_EQUAL"
    LESS_THAN = "LESS_THAN"
    LESS_THAN_OR_EQUAL = "LESS_THAN_OR_EQUAL"
    EQUAL = "EQUAL"
    NOT_EQUAL = "NOT_EQUAL"
    BETWEEN = "BETWEEN"
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    UNKNOWN = "UNKNOWN"


class ExtractionMethod(StrEnum):
    """How a criterion was turned into a structured representation."""

    RULE_BASED = "RULE_BASED"
    LLM_ASSISTED = "LLM_ASSISTED"
    MANUAL = "MANUAL"
    UNPARSED = "UNPARSED"


class EvaluationOutcome(StrEnum):
    """Three-state comparison of provided patient information to one criterion.

    - MATCH: available, sufficiently reliable information satisfies the criterion.
    - DOES_NOT_MATCH: available, sufficiently reliable information contradicts it.
    - UNKNOWN: information is missing, ambiguous, outdated, or insufficient.

    UNKNOWN is never treated as a positive match.
    """

    MATCH = "MATCH"
    DOES_NOT_MATCH = "DOES_NOT_MATCH"
    UNKNOWN = "UNKNOWN"


class EvaluationMethod(StrEnum):
    """Engine that produced a criterion-level outcome."""

    DETERMINISTIC = "DETERMINISTIC"
    LLM_ASSISTED = "LLM_ASSISTED"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    UNSUPPORTED = "UNSUPPORTED"


class EvaluationStatus(StrEnum):
    """Lifecycle status of one patient-to-trial evaluation."""

    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class EvidenceType(StrEnum):
    """Kind of evidence supporting a criterion-level outcome."""

    PATIENT_FACT = "PATIENT_FACT"
    CRITERION_TEXT = "CRITERION_TEXT"
    MISSING_INFORMATION = "MISSING_INFORMATION"
    UNSUPPORTED = "UNSUPPORTED"


# ---------------------------------------------------------------------------
# Phase 08: Authentication, Authorization, Privacy & Security
# ---------------------------------------------------------------------------


class UserRole(StrEnum):
    """Role-based access control roles enforced on the backend."""

    PATIENT = "PATIENT"
    ADMIN = "ADMIN"
    CLINICAL_RESEARCHER = "CLINICAL_RESEARCHER"
    SYSTEM_SERVICE = "SYSTEM_SERVICE"


class ConsentPurpose(StrEnum):
    """Independent consent purposes (never bundled into one checkbox)."""

    PRIVACY_POLICY = "PRIVACY_POLICY"
    TERMS_OF_SERVICE = "TERMS_OF_SERVICE"
    MEDICAL_DATA_PROCESSING = "MEDICAL_DATA_PROCESSING"
    RESEARCH_SHARING = "RESEARCH_SHARING"


class AuditOutcome(StrEnum):
    """Outcome of an audited security-relevant operation."""

    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    DENIED = "DENIED"


class DeletionRequestStatus(StrEnum):
    """Lifecycle status of a controlled account deletion request."""

    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


# ---------------------------------------------------------------------------
# Phase 13: Clinical Research Network
# ---------------------------------------------------------------------------


class InstitutionType(StrEnum):
    """Type of a registered research institution."""

    HOSPITAL = "HOSPITAL"
    CLINICAL_RESEARCH_CENTRE = "CLINICAL_RESEARCH_CENTRE"
    MEDICAL_COLLEGE = "MEDICAL_COLLEGE"
    RESEARCH_INSTITUTE = "RESEARCH_INSTITUTE"
    CLINICAL_TRIAL_ORGANISATION = "CLINICAL_TRIAL_ORGANISATION"


class InstitutionVerificationStatus(StrEnum):
    """Lifecycle verification state of a research institution.

    Registration never automatically grants VERIFIED status. Only an authorised
    TrialBridge administrator may set VERIFIED, REJECTED, or SUSPENDED.
    """

    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class InstitutionStaffRole(StrEnum):
    """Role held by a staff member within a verified institution."""

    INSTITUTION_ADMIN = "INSTITUTION_ADMIN"
    PRINCIPAL_INVESTIGATOR = "PRINCIPAL_INVESTIGATOR"
    RESEARCH_COORDINATOR = "RESEARCH_COORDINATOR"
    SITE_STAFF = "SITE_STAFF"


class InstitutionMembershipStatus(StrEnum):
    """Lifecycle status of a staff member's institution membership."""

    INVITED = "INVITED"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class SiteAvailabilityStatus(StrEnum):
    """Institution-managed site-level availability for a trial.

    Critical distinction: a registry showing RECRUITING does NOT mean that a
    specific research site currently has available participant slots. Only
    authorised staff at the site may set a value other than UNKNOWN / UNVERIFIED.
    """

    AVAILABLE = "AVAILABLE"
    NOT_CURRENTLY_ACCEPTING = "NOT_CURRENTLY_ACCEPTING"
    WAITLIST = "WAITLIST"
    UNKNOWN = "UNKNOWN"
    UNVERIFIED = "UNVERIFIED"


class EnquiryStatus(StrEnum):
    """Lifecycle status of a patient-to-centre enquiry.

    An enquiry is NOT an eligibility decision, acceptance, or enrolment. It is
    only a request for contact.
    """

    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    RECEIVED_BY_CENTRE = "RECEIVED_BY_CENTRE"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESPONSE_SENT = "RESPONSE_SENT"
    PATIENT_WITHDREW = "PATIENT_WITHDREW"
    CLOSED = "CLOSED"
    REJECTED = "REJECTED"


class EnquiryContactMethod(StrEnum):
    """Patient-preferred method of contact for an enquiry response."""

    EMAIL = "EMAIL"
    PHONE = "PHONE"
    IN_APP = "IN_APP"
