"""Normalization from external registry payloads to TrialBridge internal schemas."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from typing import Any

from app.models.enums import HospitalAvailabilityStatus, RecruitmentStatus, RegistryCode
from app.schemas.trial import ContactInfo, NormalizedLocation, NormalizedTrial
from app.services.eligibility_parser import parse_eligibility_criteria

FULL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TrialNormalizationError(ValueError):
    """Raised when a raw registry study lacks required fields to normalize safely."""


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _parse_iso_date(raw_value: Any) -> tuple[date | None, str | None]:
    """Parse strictly full YYYY-MM-DD dates without fabricating missing day/month."""
    raw = _clean_str(raw_value)
    if not raw:
        return None, None
    if FULL_DATE_RE.match(raw):
        try:
            return date.fromisoformat(raw), raw
        except ValueError:
            return None, raw
    return None, raw


def _extract_date_struct(module: dict[str, Any], key: str) -> tuple[date | None, str | None, str | None]:
    struct = _as_dict(module.get(key))
    parsed_date, raw_date = _parse_iso_date(struct.get("date"))
    date_type = _clean_str(struct.get("type"))
    return parsed_date, raw_date, date_type


def _normalize_contacts(raw_contacts: Any) -> list[ContactInfo]:
    contacts: list[ContactInfo] = []
    for item in _as_list(raw_contacts):
        data = _as_dict(item)
        contact = ContactInfo(
            name=_clean_str(data.get("name")),
            role=_clean_str(data.get("role")),
            phone=_clean_str(data.get("phone")),
            phone_ext=_clean_str(data.get("phoneExt")),
            email=_clean_str(data.get("email")),
        )
        if any([contact.name, contact.role, contact.phone, contact.email]):
            contacts.append(contact)
    return contacts


def _normalize_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _normalize_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def _compute_content_hash(payload: dict[str, Any]) -> str:
    """Compute a stable SHA-256 hash over normalized substantive trial fields."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_clinicaltrials_gov_study(raw_study: dict[str, Any]) -> NormalizedTrial:
    """Normalize a single ClinicalTrials.gov API v2 study object.

    Follows the official API v2 `protocolSection` structure without inventing
    API fields or fabricating unavailable statuses/dates.
    """
    if not isinstance(raw_study, dict):
        raise TrialNormalizationError("Raw study payload must be a JSON object.")

    protocol = _as_dict(raw_study.get("protocolSection"))
    identification = _as_dict(protocol.get("identificationModule"))
    status_mod = _as_dict(protocol.get("statusModule"))
    description = _as_dict(protocol.get("descriptionModule"))
    conditions_mod = _as_dict(protocol.get("conditionsModule"))
    design = _as_dict(protocol.get("designModule"))
    eligibility = _as_dict(protocol.get("eligibilityModule"))
    contacts_locs = _as_dict(protocol.get("contactsLocationsModule"))
    sponsors = _as_dict(protocol.get("sponsorCollaboratorsModule"))
    arms_interventions = _as_dict(protocol.get("armsInterventionsModule"))

    nct_id = _clean_str(identification.get("nctId"))
    if not nct_id:
        raise TrialNormalizationError(
            "Missing required field 'protocolSection.identificationModule.nctId'."
        )
    nct_id = nct_id.upper()

    brief_title = _clean_str(identification.get("briefTitle"))
    official_title = _clean_str(identification.get("officialTitle")) or brief_title
    if not official_title:
        raise TrialNormalizationError(
            f"Study {nct_id} is missing both officialTitle and briefTitle."
        )

    secondary_ids = [
        item for item in _as_list(identification.get("secondaryIdInfos")) if isinstance(item, dict)
    ]

    brief_summary = _clean_str(description.get("briefSummary"))
    detailed_description = _clean_str(description.get("detailedDescription"))

    conditions = [
        cleaned for item in _as_list(conditions_mod.get("conditions")) if (cleaned := _clean_str(item))
    ]
    keywords = [
        cleaned for item in _as_list(conditions_mod.get("keywords")) if (cleaned := _clean_str(item))
    ]
    interventions = [
        {
            "type": _clean_str(item.get("type")),
            "name": _clean_str(item.get("name")),
            "description": _clean_str(item.get("description")),
        }
        for item in _as_list(arms_interventions.get("interventions"))
        if isinstance(item, dict)
    ]

    study_type = _clean_str(design.get("studyType"))
    phases = [cleaned for item in _as_list(design.get("phases")) if (cleaned := _clean_str(item))]
    study_phase = ", ".join(phases) if phases else None

    enrollment_info = _as_dict(design.get("enrollmentInfo"))
    enrollment_count = _normalize_int(enrollment_info.get("count"))
    enrollment_type = _clean_str(enrollment_info.get("type"))

    raw_status = _clean_str(status_mod.get("overallStatus"))
    recruitment_status = RecruitmentStatus.from_raw(raw_status)
    why_stopped = _clean_str(status_mod.get("whyStopped"))

    eligibility_raw = _clean_str(eligibility.get("eligibilityCriteria"))
    inclusion_criteria, exclusion_criteria = parse_eligibility_criteria(eligibility_raw)
    sex = _clean_str(eligibility.get("sex"))
    minimum_age = _clean_str(eligibility.get("minimumAge"))
    maximum_age = _clean_str(eligibility.get("maximumAge"))
    healthy_volunteers_raw = eligibility.get("healthyVolunteers")
    healthy_volunteers = (
        healthy_volunteers_raw if isinstance(healthy_volunteers_raw, bool) else None
    )
    std_ages = [
        cleaned for item in _as_list(eligibility.get("stdAges")) if (cleaned := _clean_str(item))
    ]

    lead_sponsor = _as_dict(sponsors.get("leadSponsor"))
    lead_sponsor_name = _clean_str(lead_sponsor.get("name"))
    lead_sponsor_class = _clean_str(lead_sponsor.get("class"))
    collaborators = [
        {"name": _clean_str(item.get("name")), "class": _clean_str(item.get("class"))}
        for item in _as_list(sponsors.get("collaborators"))
        if isinstance(item, dict) and _clean_str(item.get("name"))
    ]

    central_contacts = _normalize_contacts(contacts_locs.get("centralContacts"))
    overall_officials = [
        {
            "name": _clean_str(item.get("name")),
            "affiliation": _clean_str(item.get("affiliation")),
            "role": _clean_str(item.get("role")),
        }
        for item in _as_list(contacts_locs.get("overallOfficials"))
        if isinstance(item, dict) and _clean_str(item.get("name"))
    ]

    locations: list[NormalizedLocation] = []
    for raw_loc in _as_list(contacts_locs.get("locations")):
        loc_dict = _as_dict(raw_loc)
        geo_point = _as_dict(loc_dict.get("geoPoint"))
        site_status_raw = _clean_str(loc_dict.get("status"))
        normalized_site_status = (
            RecruitmentStatus.from_raw(site_status_raw).value if site_status_raw else None
        )
        location = NormalizedLocation(
            facility_name=_clean_str(loc_dict.get("facility")),
            city=_clean_str(loc_dict.get("city")),
            state=_clean_str(loc_dict.get("state")),
            postal_code=_clean_str(loc_dict.get("zip")),
            country=_clean_str(loc_dict.get("country")),
            latitude=_normalize_float(geo_point.get("lat")),
            longitude=_normalize_float(geo_point.get("lon")),
            registry_site_status=normalized_site_status,
            # Strictly keep hospital-level availability UNVERIFIED on registry sync.
            hospital_availability_status=HospitalAvailabilityStatus.UNVERIFIED,
            contacts=_normalize_contacts(loc_dict.get("contacts")),
        )
        if any(
            [location.facility_name, location.city, location.state, location.country]
        ):
            locations.append(location)

    start_date, start_date_raw, start_date_type = _extract_date_struct(
        status_mod, "startDateStruct"
    )
    primary_comp_date, primary_comp_raw, primary_comp_type = _extract_date_struct(
        status_mod, "primaryCompletionDateStruct"
    )
    completion_date, completion_date_raw, completion_date_type = _extract_date_struct(
        status_mod, "completionDateStruct"
    )
    first_posted_date, _, _ = _extract_date_struct(status_mod, "studyFirstPostDateStruct")
    last_updated_date, last_updated_raw, _ = _extract_date_struct(
        status_mod, "lastUpdatePostDateStruct"
    )
    if not last_updated_raw:
        last_updated_date, last_updated_raw = _parse_iso_date(
            status_mod.get("lastUpdateSubmitDate")
        )
    status_verified_date = _clean_str(status_mod.get("statusVerifiedDate"))

    has_results = bool(raw_study.get("hasResults")) if isinstance(raw_study.get("hasResults"), bool) else False
    registry_url = f"https://clinicaltrials.gov/study/{nct_id}"

    hash_basis = {
        "registry_source": RegistryCode.CLINICALTRIALS_GOV.value,
        "registry_id": nct_id,
        "secondary_ids": secondary_ids,
        "brief_title": brief_title,
        "official_title": official_title,
        "brief_summary": brief_summary,
        "detailed_description": detailed_description,
        "conditions": conditions,
        "keywords": keywords,
        "interventions": interventions,
        "study_type": study_type,
        "phases": phases,
        "recruitment_status": recruitment_status.value,
        "raw_status": raw_status,
        "why_stopped": why_stopped,
        "eligibility_criteria_raw": eligibility_raw,
        "inclusion_criteria": inclusion_criteria,
        "exclusion_criteria": exclusion_criteria,
        "sex": sex,
        "minimum_age": minimum_age,
        "maximum_age": maximum_age,
        "healthy_volunteers": healthy_volunteers,
        "std_ages": std_ages,
        "enrollment_count": enrollment_count,
        "enrollment_type": enrollment_type,
        "lead_sponsor_name": lead_sponsor_name,
        "lead_sponsor_class": lead_sponsor_class,
        "collaborators": collaborators,
        "central_contacts": [c.model_dump() for c in central_contacts],
        "overall_officials": overall_officials,
        "start_date_raw": start_date_raw,
        "start_date_type": start_date_type,
        "primary_completion_date_raw": primary_comp_raw,
        "primary_completion_date_type": primary_comp_type,
        "completion_date_raw": completion_date_raw,
        "completion_date_type": completion_date_type,
        "registry_last_updated_raw": last_updated_raw,
        "registry_status_verified_date": status_verified_date,
        "has_results": has_results,
        "locations": [loc.model_dump(mode="json") for loc in locations],
    }
    content_hash = _compute_content_hash(hash_basis)

    return NormalizedTrial(
        registry_source=RegistryCode.CLINICALTRIALS_GOV.value,
        registry_id=nct_id,
        secondary_ids=secondary_ids,
        brief_title=brief_title,
        official_title=official_title,
        brief_summary=brief_summary,
        detailed_description=detailed_description,
        conditions=conditions,
        keywords=keywords,
        interventions=interventions,
        study_type=study_type,
        study_phase=study_phase,
        phases=phases,
        recruitment_status=recruitment_status,
        raw_status=raw_status,
        why_stopped=why_stopped,
        eligibility_criteria_raw=eligibility_raw,
        inclusion_criteria=inclusion_criteria,
        exclusion_criteria=exclusion_criteria,
        sex=sex,
        minimum_age=minimum_age,
        maximum_age=maximum_age,
        healthy_volunteers=healthy_volunteers,
        std_ages=std_ages,
        enrollment_count=enrollment_count,
        enrollment_type=enrollment_type,
        lead_sponsor_name=lead_sponsor_name,
        lead_sponsor_class=lead_sponsor_class,
        collaborators=collaborators,
        central_contacts=central_contacts,
        overall_officials=overall_officials,
        start_date=start_date,
        start_date_raw=start_date_raw,
        start_date_type=start_date_type,
        primary_completion_date=primary_comp_date,
        primary_completion_date_raw=primary_comp_raw,
        primary_completion_date_type=primary_comp_type,
        completion_date=completion_date,
        completion_date_raw=completion_date_raw,
        completion_date_type=completion_date_type,
        registry_first_posted_date=first_posted_date,
        registry_last_updated_date=last_updated_date,
        registry_last_updated_raw=last_updated_raw,
        registry_status_verified_date=status_verified_date,
        has_results=has_results,
        registry_url=registry_url,
        locations=locations,
        content_hash=content_hash,
        raw_payload=raw_study,
    )
