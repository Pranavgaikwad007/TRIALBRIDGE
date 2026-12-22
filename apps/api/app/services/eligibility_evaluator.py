"""Deterministic, criterion-level comparison of patient facts to trial criteria.

Outcomes are three-state *information comparisons*:

- ``MATCH`` — available, sufficiently reliable information satisfies the criterion.
- ``DOES_NOT_MATCH`` — available, sufficiently reliable information contradicts it.
- ``UNKNOWN`` — information is missing, ambiguous, outdated, or insufficient.

Clinical-safety guarantees enforced here:

- ``UNKNOWN`` is never converted into a positive match.
- An omitted patient field is never read as evidence that a condition is absent;
  presence-type criteria therefore evaluate to ``UNKNOWN`` when there is no
  recorded fact, never to ``DOES_NOT_MATCH`` on the strength of silence.
- A diagnosis is never inferred from a symptom or a laboratory value, and a
  medication or diagnosis is never assumed from incomplete information.
- Incompatible or unrecognised units are never compared.
- Outcomes are never a diagnosis, a treatment recommendation, or a declaration
  of clinical eligibility.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from app.models.enums import (
    CriterionCategory,
    CriterionClassification,
    CriterionOperator,
    EvaluationMethod,
    EvaluationOutcome,
    EvidenceType,
    FactConfidence,
    FactStatus,
    PatientFactType,
)
from app.services.units import convert_value

# A laboratory result older than this is treated as outdated for the purpose of
# a numeric-threshold comparison (the criterion evaluates to UNKNOWN).
DEFAULT_LAB_VALIDITY_DAYS = 365

_RELIABLE_CONFIDENCE = {FactConfidence.CERTAIN.value, FactConfidence.PROBABLE.value}
_PRESENT_STATUSES = {
    FactStatus.ACTIVE.value,
    FactStatus.HISTORICAL.value,
    FactStatus.RESOLVED.value,
}
_INCLUSION = CriterionClassification.INCLUSION.value


# ----------------------------------------------------------------------
# Inputs / outputs
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class PatientFactView:
    """A read-only view of one stored patient fact."""

    id: str | None
    fact_type: str
    code: str | None
    display: str | None
    status: str
    value_numeric: float | None
    value_text: str | None
    unit: str | None
    unit_normalized: str | None
    onset_date: date | None
    duration_days: int | None
    measured_at: datetime | None
    source: str | None
    confidence: str
    recorded_at: datetime | None


@dataclass
class PatientContext:
    """Everything the evaluator needs about a patient, and nothing more."""

    profile_id: str
    age_years: int | None
    date_of_birth: date | None
    sex: str | None
    country: str | None
    city: str | None
    region: str | None
    source: str | None
    facts: list[PatientFactView] = field(default_factory=list)

    def current_age(self, now: datetime | None = None) -> int | None:
        """Return the patient's age in whole years, or ``None`` when unknown."""
        if self.age_years is not None:
            return self.age_years
        if self.date_of_birth is None:
            return None
        today = (now or datetime.now()).date()
        years = today.year - self.date_of_birth.year
        if (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day):
            years -= 1
        return years if years >= 0 else None

    def facts_of_types(self, *types: str) -> list[PatientFactView]:
        wanted = set(types)
        return [fact for fact in self.facts if fact.fact_type in wanted]


@dataclass(frozen=True)
class EvidenceItem:
    """One supporting evidence record for a criterion outcome."""

    evidence_type: str
    description: str
    patient_fact_id: str | None = None
    source: str | None = None
    recorded_at: datetime | None = None


@dataclass(frozen=True)
class MissingInfoItem:
    """A specific piece of information whose absence produced an UNKNOWN outcome."""

    criterion_id: str | None
    category: str
    description: str


@dataclass
class CriterionEvaluation:
    """The three-state outcome for one criterion, with its evidence."""

    outcome: str
    method: str
    explanation: str
    comparison: dict[str, Any] = field(default_factory=dict)
    evidence: list[EvidenceItem] = field(default_factory=list)
    missing_information: list[MissingInfoItem] = field(default_factory=list)


def build_patient_context(profile: Any, facts: list[Any]) -> PatientContext:
    """Build a :class:`PatientContext` from ORM profile/fact objects."""
    views = [
        PatientFactView(
            id=getattr(fact, "id", None),
            fact_type=str(getattr(fact, "fact_type", "") or ""),
            code=getattr(fact, "code", None),
            display=getattr(fact, "display", None),
            status=str(getattr(fact, "status", FactStatus.UNKNOWN.value) or ""),
            value_numeric=getattr(fact, "value_numeric", None),
            value_text=getattr(fact, "value_text", None),
            unit=getattr(fact, "unit", None),
            unit_normalized=getattr(fact, "unit_normalized", None),
            onset_date=getattr(fact, "onset_date", None),
            duration_days=getattr(fact, "duration_days", None),
            measured_at=getattr(fact, "measured_at", None),
            source=getattr(fact, "source", None),
            confidence=str(getattr(fact, "confidence", FactConfidence.UNKNOWN.value) or ""),
            recorded_at=getattr(fact, "recorded_at", None),
        )
        for fact in facts
    ]
    return PatientContext(
        profile_id=str(getattr(profile, "id", "")),
        age_years=getattr(profile, "age_years", None),
        date_of_birth=getattr(profile, "date_of_birth", None),
        sex=getattr(profile, "sex", None),
        country=getattr(profile, "country", None),
        city=getattr(profile, "city", None),
        region=getattr(profile, "region", None),
        source=getattr(profile, "source", None),
        facts=views,
    )


# ----------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------
def _apply_classification(predicate: bool | None, classification: str) -> str:
    """Map "is the criterion's predicate true?" plus inclusion/exclusion to an outcome."""
    if predicate is None:
        return EvaluationOutcome.UNKNOWN.value
    if classification == _INCLUSION:
        return (
            EvaluationOutcome.MATCH.value if predicate else EvaluationOutcome.DOES_NOT_MATCH.value
        )
    return (
        EvaluationOutcome.MATCH.value
        if not predicate
        else EvaluationOutcome.DOES_NOT_MATCH.value
    )


def _blocked(criterion: Any) -> CriterionEvaluation | None:
    """Return an UNKNOWN evaluation for criteria we cannot evaluate, else ``None``."""
    category = str(getattr(criterion, "category", "") or "")
    requires_review = bool(getattr(criterion, "requires_review", False))
    if requires_review or category == CriterionCategory.UNPARSED.value:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.HUMAN_REVIEW_REQUIRED.value,
            explanation=(
                "This criterion could not be interpreted with sufficient confidence, so it "
                "requires human review. Additional information is required."
            ),
            comparison={"category": category, "requires_review": True},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.UNSUPPORTED.value,
                    description="Criterion preserved verbatim for human review.",
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=category or CriterionCategory.UNPARSED.value,
                    description=(
                        "A reliable structured interpretation of this criterion is required."
                    ),
                )
            ],
        )
    if category in {
        CriterionCategory.OTHER.value,
        CriterionCategory.GEOGRAPHY.value,
        CriterionCategory.PROCEDURE.value,
        CriterionCategory.TEMPORAL.value,
    }:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.UNSUPPORTED.value,
            explanation=(
                "This criterion's category is not evaluated automatically, so no comparison was "
                "made. Additional information and human review are required."
            ),
            comparison={"category": category, "supported": False},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.UNSUPPORTED.value,
                    description=f"Criterion category '{category}' is not automatically evaluated.",
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=category,
                    description="This criterion requires human review.",
                )
            ],
        )
    return None


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    cleaned = "".join(ch.lower() if ch.isalnum() else " " for ch in str(text))
    return {token for token in cleaned.split() if len(token) > 1}


def _term_matches(term: str, fact: PatientFactView) -> bool:
    """Conservative term-to-fact match used for condition/medication criteria."""
    term_tokens = _tokens(term)
    if not term_tokens:
        return False
    for candidate in (fact.code, fact.display, fact.value_text):
        if not candidate:
            continue
        lowered_term = term.lower().strip()
        lowered_candidate = str(candidate).lower().strip()
        if not lowered_candidate:
            continue
        if lowered_term == lowered_candidate:
            return True
        if lowered_term in lowered_candidate or lowered_candidate in lowered_term:
            return True
        candidate_tokens = _tokens(candidate)
        if candidate_tokens:
            overlap = len(term_tokens & candidate_tokens)
            if overlap / len(term_tokens) >= 0.6:
                return True
    return False


def _explain_state(outcome: str, positive: str, negative: str) -> str:
    if outcome == EvaluationOutcome.MATCH.value:
        return positive
    if outcome == EvaluationOutcome.DOES_NOT_MATCH.value:
        return negative
    return ""


# ----------------------------------------------------------------------
# Category evaluators
# ----------------------------------------------------------------------
def _evaluate_age(criterion: Any, patient: PatientContext, now: datetime) -> CriterionEvaluation:
    operator = str(getattr(criterion, "operator", CriterionOperator.UNKNOWN.value))
    age = patient.current_age(now)
    if age is None:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                "Age is not available in the provided information. "
                "Additional information is required."
            ),
            comparison={"available": False, "operator": operator},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.MISSING_INFORMATION.value,
                    description="No age or date of birth was provided.",
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=CriterionCategory.AGE.value,
                    description="The patient's age (or date of birth) is required.",
                )
            ],
        )

    value_min = getattr(criterion, "value_min", None)
    value_max = getattr(criterion, "value_max", None)
    predicate: bool | None
    if operator == CriterionOperator.BETWEEN.value:
        predicate = (
            None
            if value_min is None or value_max is None
            else float(value_min) <= age <= float(value_max)
        )
    elif operator == CriterionOperator.GREATER_THAN.value:
        predicate = None if value_min is None else age > float(value_min)
    elif operator == CriterionOperator.GREATER_THAN_OR_EQUAL.value:
        predicate = None if value_min is None else age >= float(value_min)
    elif operator == CriterionOperator.LESS_THAN.value:
        predicate = None if value_max is None else age < float(value_max)
    elif operator == CriterionOperator.LESS_THAN_OR_EQUAL.value:
        predicate = None if value_max is None else age <= float(value_max)
    elif operator == CriterionOperator.EQUAL.value:
        target = value_min if value_min is not None else value_max
        predicate = None if target is None else age == float(target)
    else:
        predicate = None

    outcome = _apply_classification(predicate, str(getattr(criterion, "classification", "")))
    if predicate is None:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                "The age criterion could not be evaluated automatically. Additional information "
                "and human review are required."
            ),
            comparison={"age": age, "operator": operator},
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=CriterionCategory.AGE.value,
                    description="The age criterion requires human review.",
                )
            ],
        )
    range_text = _age_range_text(operator, value_min, value_max)
    explanation = _explain_state(
        outcome,
        f"Patient age {age} years is consistent with this criterion ({range_text}).",
        f"Patient age {age} years is inconsistent with this criterion ({range_text}).",
    )
    return CriterionEvaluation(
        outcome=outcome,
        method=EvaluationMethod.DETERMINISTIC.value,
        explanation=explanation,
        comparison={
            "age": age,
            "operator": operator,
            "value_min": value_min,
            "value_max": value_max,
        },
        evidence=[
            EvidenceItem(
                evidence_type=EvidenceType.PATIENT_FACT.value,
                description=f"Patient age {age} years (from profile).",
                source=patient.source,
            )
        ],
    )


def _age_range_text(operator: str, value_min: Any, value_max: Any) -> str:
    if operator == CriterionOperator.BETWEEN.value:
        return f"required age {value_min}-{value_max} years"
    if operator in (
        CriterionOperator.GREATER_THAN.value,
        CriterionOperator.GREATER_THAN_OR_EQUAL.value,
    ):
        symbol = ">=" if operator == CriterionOperator.GREATER_THAN_OR_EQUAL.value else ">"
        return f"required age {symbol} {value_min} years"
    symbol = "<=" if operator == CriterionOperator.LESS_THAN_OR_EQUAL.value else "<"
    return f"required age {symbol} {value_max} years"


def _evaluate_sex(criterion: Any, patient: PatientContext, now: datetime) -> CriterionEvaluation:
    required = str(getattr(criterion, "value_text", "") or "").strip().upper()
    if required not in {"MALE", "FEMALE"}:
        return _unsupported_sex(criterion)
    provided = (patient.sex or "").strip().upper()
    if not provided:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                "Sex is required by this criterion but was not provided. Additional information "
                "is required."
            ),
            comparison={"required": required, "available": False},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.MISSING_INFORMATION.value,
                    description="No sex was provided in the patient information.",
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=CriterionCategory.SEX.value,
                    description=(
                        f"Participant sex ({required.lower()}) is required by this criterion."
                    ),
                )
            ],
        )
    predicate = _normalize_sex(provided) == required
    outcome = _apply_classification(predicate, str(getattr(criterion, "classification", "")))
    explanation = _explain_state(
        outcome,
        f"Provided sex ({provided.lower()}) is consistent with this criterion.",
        f"Provided sex ({provided.lower()}) is inconsistent with this criterion.",
    )
    return CriterionEvaluation(
        outcome=outcome,
        method=EvaluationMethod.DETERMINISTIC.value,
        explanation=explanation,
        comparison={"required": required, "provided": provided},
        evidence=[
            EvidenceItem(
                evidence_type=EvidenceType.PATIENT_FACT.value,
                description=f"Patient sex: {provided.lower()} (from profile).",
                source=patient.source,
            )
        ],
    )


def _normalize_sex(value: str) -> str:
    lowered = value.strip().upper()
    if lowered in {"M", "MALE"}:
        return "MALE"
    if lowered in {"F", "FEMALE"}:
        return "FEMALE"
    return lowered


def _unsupported_sex(criterion: Any) -> CriterionEvaluation:
    return CriterionEvaluation(
        outcome=EvaluationOutcome.UNKNOWN.value,
        method=EvaluationMethod.UNSUPPORTED.value,
        explanation=(
            "The sex requirement could not be interpreted reliably. Human review is required."
        ),
        comparison={"supported": False},
        missing_information=[
            MissingInfoItem(
                criterion_id=getattr(criterion, "criterion_id", None),
                category=CriterionCategory.SEX.value,
                description="The sex requirement requires human review.",
            )
        ],
    )


def _evaluate_lab(criterion: Any, patient: PatientContext, now: datetime) -> CriterionEvaluation:
    entities = getattr(criterion, "entities", None) or {}
    analyte = str(entities.get("analyte") or "").strip().lower()
    display = str(entities.get("analyte_display") or analyte)
    operator = str(getattr(criterion, "operator", CriterionOperator.UNKNOWN.value))
    criterion_unit = getattr(criterion, "unit_normalized", None) or getattr(criterion, "unit", None)

    candidates = [
        fact
        for fact in patient.facts_of_types(PatientFactType.LABORATORY.value)
        if _lab_fact_matches(analyte, fact)
    ]
    if not candidates:
        return _lab_unknown(
            criterion,
            display,
            "No recorded laboratory result for this analyte was provided.",
            "A laboratory result for this analyte is required.",
            operator,
        )

    fact = _most_recent(candidates)
    if fact.value_numeric is None:
        return _lab_unknown(
            criterion,
            display,
            "A recorded laboratory result exists but has no numeric value.",
            f"A numeric {display} value is required.",
            operator,
            fact=fact,
        )

    if fact.confidence not in _RELIABLE_CONFIDENCE:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                f"The recorded {display} value is of uncertain reliability, so it is not treated "
                "as sufficient. Additional information is required."
            ),
            comparison={"analyte": analyte, "reliability": fact.confidence},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.MISSING_INFORMATION.value,
                    description=f"{display} result reliability is '{fact.confidence}'.",
                    patient_fact_id=fact.id,
                    source=fact.source,
                    recorded_at=fact.recorded_at,
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=CriterionCategory.LABORATORY.value,
                    description=f"A confirmed {display} result is required.",
                )
            ],
        )

    measured = fact.measured_at or fact.recorded_at
    if measured is not None:
        measured_aware = measured if measured.tzinfo else measured.replace(tzinfo=now.tzinfo)
        if (now - measured_aware) > timedelta(days=DEFAULT_LAB_VALIDITY_DAYS):
            return CriterionEvaluation(
                outcome=EvaluationOutcome.UNKNOWN.value,
                method=EvaluationMethod.DETERMINISTIC.value,
                explanation=(
                    f"The recorded {display} result is older than {DEFAULT_LAB_VALIDITY_DAYS} days "
                    "and is treated as outdated. A current result is required."
                ),
                comparison={"analyte": analyte, "measured_at": measured.isoformat()},
                evidence=[
                    EvidenceItem(
                        evidence_type=EvidenceType.MISSING_INFORMATION.value,
                        description=(
                            f"{display} result is outdated "
                            f"({measured.date().isoformat()})."
                        ),
                        patient_fact_id=fact.id,
                        source=fact.source,
                        recorded_at=fact.recorded_at,
                    )
                ],
                missing_information=[
                    MissingInfoItem(
                        criterion_id=getattr(criterion, "criterion_id", None),
                        category=CriterionCategory.LABORATORY.value,
                        description=f"A current {display} result is required.",
                    )
                ],
            )

    patient_unit = fact.unit_normalized or fact.unit
    converted = _convert_for_comparison(fact.value_numeric, patient_unit, criterion_unit)
    if converted is None:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                f"The units of the recorded {display} value "
                f"({patient_unit or 'not specified'}) cannot be reconciled with the criterion "
                f"({criterion_unit or 'not specified'}), so no comparison was made. "
                "Additional information is required."
            ),
            comparison={
                "analyte": analyte,
                "patient_unit": patient_unit,
                "criterion_unit": criterion_unit,
                "comparable": False,
            },
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.MISSING_INFORMATION.value,
                    description=(
                        f"Incompatible or missing units for {display}: patient "
                        f"'{patient_unit}', criterion '{criterion_unit}'."
                    ),
                    patient_fact_id=fact.id,
                    source=fact.source,
                    recorded_at=fact.recorded_at,
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=CriterionCategory.LABORATORY.value,
                    description=f"A {display} result in comparable units is required.",
                )
            ],
        )

    value_min = getattr(criterion, "value_min", None)
    value_max = getattr(criterion, "value_max", None)
    predicate = _numeric_predicate(operator, converted, value_min, value_max)
    if predicate is None:
        return _lab_unknown(
            criterion,
            display,
            "The laboratory threshold could not be evaluated automatically.",
            f"{display} requires human review.",
            operator,
            fact=fact,
        )

    outcome = _apply_classification(predicate, str(getattr(criterion, "classification", "")))
    unit_label = criterion_unit or ""
    threshold_text = _threshold_text(operator, value_min, value_max, unit_label)
    explanation = _explain_state(
        outcome,
        f"Recorded {display} {converted:g} {unit_label} is consistent with this criterion "
        f"({threshold_text}).",
        f"Recorded {display} {converted:g} {unit_label} is inconsistent with this criterion "
        f"({threshold_text}).",
    )
    evidence = [
        EvidenceItem(
            evidence_type=EvidenceType.PATIENT_FACT.value,
            description=(
                f"{display}: {fact.value_numeric:g} "
                f"{fact.unit or ''} (compared as {converted:g} {unit_label})".strip()
            ),
            patient_fact_id=fact.id,
            source=fact.source,
            recorded_at=fact.recorded_at,
        )
    ]
    return CriterionEvaluation(
        outcome=outcome,
        method=EvaluationMethod.DETERMINISTIC.value,
        explanation=explanation,
        comparison={
            "analyte": analyte,
            "patient_value": converted,
            "unit": unit_label,
            "operator": operator,
            "value_min": value_min,
            "value_max": value_max,
        },
        evidence=evidence,
    )


def _lab_fact_matches(analyte: str, fact: PatientFactView) -> bool:
    if not analyte:
        return False
    for candidate in (fact.code, fact.display):
        if not candidate:
            continue
        lowered = str(candidate).lower()
        if analyte in lowered or lowered in analyte:
            return True
    return False


def _most_recent(facts: list[PatientFactView]) -> PatientFactView:
    def _key(fact: PatientFactView) -> datetime:
        stamp = fact.measured_at or fact.recorded_at
        if stamp is None:
            return datetime.min
        return stamp.replace(tzinfo=None)

    return max(facts, key=_key)


def _convert_for_comparison(
    value: float, patient_unit: str | None, criterion_unit: str | None
) -> float | None:
    """Convert a patient value into the criterion's unit, or ``None`` if not comparable."""
    if not patient_unit and not criterion_unit:
        return None  # cannot verify that an unlabelled value matches an unlabelled criterion
    converted = convert_value(value, patient_unit, criterion_unit)
    if converted is not None:
        return converted
    # Fall back to an exact raw-unit match when both units are unrecognised but identical.
    if (
        patient_unit
        and criterion_unit
        and patient_unit.strip().lower() == criterion_unit.strip().lower()
    ):
        return value
    return None


def _numeric_predicate(
    operator: str, value: float, value_min: Any, value_max: Any
) -> bool | None:
    if operator == CriterionOperator.BETWEEN.value:
        if value_min is None or value_max is None:
            return None
        return float(value_min) <= value <= float(value_max)
    if operator == CriterionOperator.GREATER_THAN.value:
        return None if value_min is None else value > float(value_min)
    if operator == CriterionOperator.GREATER_THAN_OR_EQUAL.value:
        return None if value_min is None else value >= float(value_min)
    if operator == CriterionOperator.LESS_THAN.value:
        return None if value_max is None else value < float(value_max)
    if operator == CriterionOperator.LESS_THAN_OR_EQUAL.value:
        return None if value_max is None else value <= float(value_max)
    if operator == CriterionOperator.EQUAL.value:
        target = value_min if value_min is not None else value_max
        return None if target is None else value == float(target)
    return None


def _threshold_text(operator: str, value_min: Any, value_max: Any, unit: str) -> str:
    if operator == CriterionOperator.BETWEEN.value:
        return f"required {value_min}-{value_max} {unit}".strip()
    if operator in (
        CriterionOperator.GREATER_THAN.value,
        CriterionOperator.GREATER_THAN_OR_EQUAL.value,
    ):
        symbol = ">=" if operator == CriterionOperator.GREATER_THAN_OR_EQUAL.value else ">"
        return f"required {symbol} {value_min} {unit}".strip()
    symbol = "<=" if operator == CriterionOperator.LESS_THAN_OR_EQUAL.value else "<"
    return f"required {symbol} {value_max} {unit}".strip()


def _lab_unknown(
    criterion: Any,
    display: str,
    explanation: str,
    missing: str,
    operator: str,
    *,
    fact: PatientFactView | None = None,
) -> CriterionEvaluation:
    evidence: list[EvidenceItem] = []
    if fact is not None:
        evidence.append(
            EvidenceItem(
                evidence_type=EvidenceType.PATIENT_FACT.value,
                description=f"{display} result recorded without a usable numeric value.",
                patient_fact_id=fact.id,
                source=fact.source,
                recorded_at=fact.recorded_at,
            )
        )
    evidence.append(
        EvidenceItem(
            evidence_type=EvidenceType.MISSING_INFORMATION.value, description=missing
        )
    )
    return CriterionEvaluation(
        outcome=EvaluationOutcome.UNKNOWN.value,
        method=EvaluationMethod.DETERMINISTIC.value,
        explanation=explanation,
        comparison={"analyte": display, "operator": operator, "available": False},
        evidence=evidence,
        missing_information=[
            MissingInfoItem(
                criterion_id=getattr(criterion, "criterion_id", None),
                category=CriterionCategory.LABORATORY.value,
                description=missing,
            )
        ],
    )


def _evaluate_presence(
    criterion: Any,
    patient: PatientContext,
    fact_types: tuple[str, ...],
    label: str,
) -> CriterionEvaluation:
    operator = str(getattr(criterion, "operator", CriterionOperator.UNKNOWN.value))
    term = str(getattr(criterion, "value_text", "") or "").strip()
    if not term or operator not in {
        CriterionOperator.PRESENT.value,
        CriterionOperator.ABSENT.value,
    }:
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.UNSUPPORTED.value,
            explanation=(
                f"The {label} requirement could not be interpreted reliably. "
                "Human review is required."
            ),
            comparison={"supported": False},
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=str(getattr(criterion, "category", "") or ""),
                    description=f"The {label} requirement requires human review.",
                )
            ],
        )

    matches = [fact for fact in patient.facts_of_types(*fact_types) if _term_matches(term, fact)]
    confirmed = [fact for fact in matches if _fact_confirms_presence(fact)]
    uncertain = [fact for fact in matches if not _fact_confirms_presence(fact)]

    if not matches:
        # Absence of a recorded fact is NOT evidence that the condition is absent.
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                f"No recorded information about '{term}' was provided. A missing record does not "
                "mean the patient does not have this condition. Additional information is required."
            ),
            comparison={"term": term, "recorded": False},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.MISSING_INFORMATION.value,
                    description=f"No recorded {label} information matching '{term}'.",
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=str(getattr(criterion, "category", "") or ""),
                    description=f"Recorded information about '{term}' is required.",
                )
            ],
        )

    if not confirmed and uncertain:
        fact = uncertain[0]
        return CriterionEvaluation(
            outcome=EvaluationOutcome.UNKNOWN.value,
            method=EvaluationMethod.DETERMINISTIC.value,
            explanation=(
                f"A recorded entry for '{term}' is not confirmed (status or reliability is "
                "uncertain), so it is not treated as sufficient. "
                "Additional information is required."
            ),
            comparison={"term": term, "status": fact.status, "reliability": fact.confidence},
            evidence=[
                EvidenceItem(
                    evidence_type=EvidenceType.MISSING_INFORMATION.value,
                    description=f"Recorded {label} entry for '{term}' is not confirmed.",
                    patient_fact_id=fact.id,
                    source=fact.source,
                    recorded_at=fact.recorded_at,
                )
            ],
            missing_information=[
                MissingInfoItem(
                    criterion_id=getattr(criterion, "criterion_id", None),
                    category=str(getattr(criterion, "category", "") or ""),
                    description=f"Confirmation of '{term}' is required.",
                )
            ],
        )

    # Confirmed presence. ABSENT-type criteria are contradicted; PRESENT-type satisfied.
    predicate = operator == CriterionOperator.PRESENT.value
    outcome = _apply_classification(predicate, str(getattr(criterion, "classification", "")))
    fact = confirmed[0]
    explanation = _explain_state(
        outcome,
        f"Recorded information confirms '{term}' ({label}), "
        "which is consistent with this criterion.",
        f"Recorded information confirms '{term}' ({label}), "
        "which is inconsistent with this criterion.",
    )
    return CriterionEvaluation(
        outcome=outcome,
        method=EvaluationMethod.DETERMINISTIC.value,
        explanation=explanation,
        comparison={"term": term, "operator": operator, "confirmed": True},
        evidence=[
            EvidenceItem(
                evidence_type=EvidenceType.PATIENT_FACT.value,
                description=(
                    f"{fact.display or fact.code or term} (status {fact.status}, "
                    f"reliability {fact.confidence})."
                ),
                patient_fact_id=fact.id,
                source=fact.source,
                recorded_at=fact.recorded_at,
            )
        ],
    )


def _fact_confirms_presence(fact: PatientFactView) -> bool:
    return fact.status in _PRESENT_STATUSES and fact.confidence in _RELIABLE_CONFIDENCE


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
def evaluate_criterion(
    criterion: Any,
    patient: PatientContext,
    *,
    now: datetime | None = None,
) -> CriterionEvaluation:
    """Evaluate one criterion against a patient context.

    ``criterion`` is any object exposing ``criterion_id``, ``classification``,
    ``category``, ``operator``, ``value_min``, ``value_max``, ``value_text``,
    ``unit``, ``unit_normalized``, ``entities`` and ``requires_review`` (both the
    ORM model and the extraction dataclass satisfy this).
    """
    moment = now or datetime.now()
    blocked = _blocked(criterion)
    if blocked is not None:
        return blocked

    category = str(getattr(criterion, "category", "") or "")
    if category == CriterionCategory.AGE.value:
        return _evaluate_age(criterion, patient, moment)
    if category == CriterionCategory.SEX.value:
        return _evaluate_sex(criterion, patient, moment)
    if category == CriterionCategory.LABORATORY.value:
        return _evaluate_lab(criterion, patient, moment)
    if category == CriterionCategory.CONDITION.value:
        return _evaluate_presence(
            criterion,
            patient,
            (PatientFactType.CONDITION.value, PatientFactType.MEDICAL_HISTORY.value),
            "diagnosis",
        )
    if category == CriterionCategory.MEDICATION.value:
        return _evaluate_presence(
            criterion, patient, (PatientFactType.MEDICATION.value,), "medication"
        )
    if category == CriterionCategory.TREATMENT_HISTORY.value:
        return _evaluate_presence(
            criterion,
            patient,
            (PatientFactType.MEDICATION.value, PatientFactType.TREATMENT.value),
            "treatment history",
        )
    return CriterionEvaluation(
        outcome=EvaluationOutcome.UNKNOWN.value,
        method=EvaluationMethod.UNSUPPORTED.value,
        explanation="This criterion is not evaluated automatically. Human review is required.",
        comparison={"category": category, "supported": False},
        missing_information=[
            MissingInfoItem(
                criterion_id=getattr(criterion, "criterion_id", None),
                category=category or CriterionCategory.OTHER.value,
                description="This criterion requires human review.",
            )
        ],
    )


__all__ = [
    "DEFAULT_LAB_VALIDITY_DAYS",
    "CriterionEvaluation",
    "EvidenceItem",
    "MissingInfoItem",
    "PatientContext",
    "PatientFactView",
    "build_patient_context",
    "evaluate_criterion",
]
