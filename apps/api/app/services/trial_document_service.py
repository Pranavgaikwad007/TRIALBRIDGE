"""Transforms normalized registry records into focused, searchable documents.

Rather than flattening a trial into one unstructured string, each trial is
represented by a small number of semantically distinct documents so that
different query intents (topic discovery vs. eligibility wording) match the most
relevant facet:

1. ``OVERVIEW``                  — what the study is about.
2. ``CONDITIONS_INTERVENTIONS``  — diseases studied and treatments/interventions.
3. ``ELIGIBILITY``               — who the study is looking for.

Provenance (registry source, registry identifier, source URL) is preserved in
every document's metadata so results can always be resolved back to the
authoritative PostgreSQL record.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from app.models.enums import DocumentVariant
from app.models.trial import Trial


@dataclass(frozen=True)
class TrialDocument:
    """One indexable document variant derived from a normalized trial."""

    document_id: str
    trial_id: str
    variant: DocumentVariant
    text: str
    content_hash: str
    metadata: dict[str, Any]


def document_id_for(trial_id: str, variant: DocumentVariant) -> str:
    """Stable, deterministic document identifier: ``{trial_id}::{variant}``."""
    return f"{trial_id}::{variant.value}"


def hash_document_text(text: str) -> str:
    """SHA-256 hash of the normalized document text (used to skip re-embeddings)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _clean(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split()).strip()


def _clean_list(values: object) -> list[str]:
    if not isinstance(values, (list, tuple)):
        return []
    cleaned = [_clean(item) for item in values]
    return [item for item in cleaned if item]


def _format_interventions(interventions: object) -> list[str]:
    formatted: list[str] = []
    if not isinstance(interventions, (list, tuple)):
        return formatted
    for entry in interventions:
        if isinstance(entry, dict):
            name = _clean(entry.get("name"))
            kind = _clean(entry.get("type") or entry.get("interventionType"))
            description = _clean(entry.get("description"))
            label = " – ".join(part for part in (name, kind) if part)
            if not label:
                continue
            formatted.append(f"{label}: {description}" if description else label)
        else:
            text = _clean(entry)
            if text:
                formatted.append(text)
    return formatted


def _countries(trial: Trial) -> list[str]:
    return sorted({_clean(location.country) for location in trial.locations if location.country})


def _metadata_for(trial: Trial, variant: DocumentVariant, content_hash: str) -> dict[str, Any]:
    """Scalar-only metadata for the vector store (no nested/unrelated content)."""
    return {
        "trial_id": trial.id,
        "registry_source": trial.registry_source,
        "registry_id": trial.registry_id,
        "recruitment_status": trial.recruitment_status,
        "study_phase": trial.study_phase or "",
        "countries_csv": "|".join(_countries(trial)),
        "conditions_csv": "|".join(_clean_list(trial.conditions)),
        "document_variant": variant.value,
        "content_hash": content_hash,
        "registry_last_updated": (
            trial.registry_last_updated_date.isoformat() if trial.registry_last_updated_date else ""
        ),
        "source_url": trial.registry_url,
    }


def _overview_sections(trial: Trial) -> list[str]:
    sections = [
        _clean(trial.official_title),
        _clean(trial.brief_title),
        _clean(trial.brief_summary),
        _clean(trial.detailed_description),
    ]
    conditions = _clean_list(trial.conditions)
    if conditions:
        sections.append("Conditions: " + ", ".join(conditions))
    keywords = _clean_list(trial.keywords)
    if keywords:
        sections.append("Keywords: " + ", ".join(keywords))
    phase_bits = _clean_list(trial.phases) or ([trial.study_phase] if trial.study_phase else [])
    phase_bits = [bit for bit in phase_bits if bit]
    if phase_bits:
        sections.append("Phase: " + ", ".join(phase_bits))
    if trial.study_type:
        sections.append("Study type: " + _clean(trial.study_type))
    return sections


def _conditions_interventions_sections(trial: Trial) -> list[str]:
    sections: list[str] = []
    conditions = _clean_list(trial.conditions)
    if conditions:
        sections.append("Conditions: " + ", ".join(conditions))
    interventions = _format_interventions(trial.interventions)
    if interventions:
        sections.append("Interventions: " + "; ".join(interventions))
    keywords = _clean_list(trial.keywords)
    if keywords:
        sections.append("Keywords: " + ", ".join(keywords))
    return sections


def _eligibility_sections(trial: Trial) -> list[str]:
    sections: list[str] = []
    if trial.eligibility_criteria_raw:
        sections.append(_clean(trial.eligibility_criteria_raw))
    inclusion = _clean_list(trial.inclusion_criteria)
    if inclusion:
        sections.append("Inclusion criteria: " + " ".join(inclusion))
    exclusion = _clean_list(trial.exclusion_criteria)
    if exclusion:
        sections.append("Exclusion criteria: " + " ".join(exclusion))
    demographics: list[str] = []
    if trial.sex:
        demographics.append("sex: " + _clean(trial.sex))
    if trial.minimum_age:
        demographics.append("minimum age: " + _clean(trial.minimum_age))
    if trial.maximum_age:
        demographics.append("maximum age: " + _clean(trial.maximum_age))
    std_ages = _clean_list(trial.std_ages)
    if std_ages:
        demographics.append("age groups: " + ", ".join(std_ages))
    if trial.healthy_volunteers is not None:
        demographics.append(
            "accepts healthy volunteers: " + ("yes" if trial.healthy_volunteers else "no")
        )
    if demographics:
        sections.append("Eligibility demographics: " + ", ".join(demographics))
    return sections


_SECTION_BUILDERS = {
    DocumentVariant.OVERVIEW: _overview_sections,
    DocumentVariant.CONDITIONS_INTERVENTIONS: _conditions_interventions_sections,
    DocumentVariant.ELIGIBILITY: _eligibility_sections,
}


def build_document(trial: Trial, variant: DocumentVariant) -> TrialDocument | None:
    """Build a single document variant, or ``None`` when it has no content.

    Returning ``None`` for empty variants avoids indexing meaningless vectors
    (for example, a trial with no published eligibility criteria).
    """
    sections = [section for section in _SECTION_BUILDERS[variant](trial) if section]
    if not sections:
        return None
    text = "\n".join(sections)
    content_hash = hash_document_text(text)
    return TrialDocument(
        document_id=document_id_for(trial.id, variant),
        trial_id=trial.id,
        variant=variant,
        text=text,
        content_hash=content_hash,
        metadata=_metadata_for(trial, variant, content_hash),
    )


def build_documents(trial: Trial) -> list[TrialDocument]:
    """Build every non-empty searchable document variant for a trial."""
    documents: list[TrialDocument] = []
    for variant in DocumentVariant:
        document = build_document(trial, variant)
        if document is not None:
            documents.append(document)
    return documents
