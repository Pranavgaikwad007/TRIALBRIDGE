"""Rule-based extraction of structured eligibility criteria from registry text.

Registry eligibility criteria are published as free text. This service turns
each criterion into a structured representation *where the language clearly
supports it* and preserves everything else verbatim for human review.

Design rules (see the Phase 05 requirements):

- The **original registry text is never discarded** — it is always stored on
  the criterion alongside any structured interpretation.
- Complicated or ambiguous medical language is **not** force-fit into a wrong
  structure. When confidence is below the configured threshold the criterion is
  preserved with ``category=UNPARSED`` and ``requires_review=True``.
- Extraction is deterministic by default. An optional LLM-assisted interpreter
  (:mod:`app.services.eligibility_llm`) may be layered on for complex criteria
  when explicitly enabled and configured.
- Age, sex and simple numeric laboratory thresholds are extracted with high
  confidence; condition / medication / treatment mentions are extracted as
  presence requirements with a moderate, explicitly recorded confidence.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.core.config import Settings, get_settings
from app.models.enums import (
    CriterionCategory,
    CriterionClassification,
    CriterionOperator,
    ExtractionMethod,
)
from app.services.eligibility_parser import parse_eligibility_criteria
from app.services.units import normalize_unit

logger = logging.getLogger(__name__)

# Bumped whenever extraction behaviour changes so re-extractions are traceable.
EXTRACTION_VERSION = "1.0.0"

_SPACE_RE = re.compile(r"\s+")

# ----------------------------------------------------------------------
# Pattern constants
# ----------------------------------------------------------------------
_AGE_BETWEEN_RE = re.compile(
    r"(?:between|from)\s*(?P<min>\d{1,3})\s*(?:and|to|-|\u2013|through)\s*(?P<max>\d{1,3})"
    r"\s*(?:years?|yrs?)(?:\s*(?:of\s+age|old))?",
    re.IGNORECASE,
)
_AGE_MIN_RE = re.compile(
    r"(?:(?:at\s+least|minimum(?:\s+of|\s+age\s+of)?|no\s+less\s+than)\s*)?"
    r"(?P<op>>=|>=|\u2265|>)\s*"
    r"(?P<value>\d{1,3})\s*(?:years?|yrs?)(?:\s*(?:of\s+age|old|and\s+older|or\s+older))?",
    re.IGNORECASE,
)
_AGE_MIN_WORDS_RE = re.compile(
    r"(?P<value>\d{1,3})\s*(?:years?|yrs?)\s*(?:of\s+age\s*)?"
    r"(?P<tail>or\s+(?:older|above|more)|and\s+(?:older|above)|of\s+age\s+or\s+older|and\s+above)",
    re.IGNORECASE,
)
_AGE_MAX_WORDS_RE = re.compile(
    r"(?P<value>\d{1,3})\s*(?:years?|yrs?)\s*(?:of\s+age\s*)?"
    r"(?P<tail>or\s+(?:younger|below|under)|and\s+(?:younger|below)|of\s+age\s+or\s+younger)",
    re.IGNORECASE,
)
_AGE_MAX_RE = re.compile(
    r"(?:(?:at\s+most|maximum(?:\s+of|\s+age\s+of)?|no\s+more\s+than|up\s+to)\s*)?"
    r"(?P<op><=|<=|\u2264|<)\s*"
    r"(?P<value>\d{1,3})\s*(?:years?|yrs?)(?:\s*(?:of\s+age|old))?",
    re.IGNORECASE,
)
_AGE_OVER_RE = re.compile(r"(?:older\s+than|over|above)\s*(?P<value>\d{1,3})", re.IGNORECASE)
_AGE_UNDER_RE = re.compile(r"(?:younger\s+than|under|below)\s*(?P<value>\d{1,3})", re.IGNORECASE)

_TEMPORAL_RE = re.compile(
    r"(?:within|in|during)\s*(?:the\s*)?(?:last|past|previous|prior)\s*"
    r"(?P<value>\d{1,4})\s*(?P<unit>days?|weeks?|months?|years?)",
    re.IGNORECASE,
)

_LAB_BETWEEN_RE = re.compile(
    r"(?:between|from)\s*(?P<min>[\d,]+(?:\.\d+)?)\s*(?:and|to|-|\u2013)\s*"
    r"(?P<max>[\d,]+(?:\.\d+)?)\s*(?P<unit>[A-Za-z\u00b5\u03bc%^/*x0-9.\-]*)",
    re.IGNORECASE,
)
_LAB_THRESHOLD_RE = re.compile(
    r"(?P<op>>=|<=|\u2265|\u2264|>|<|greater\s+than\s+or\s+equal\s+to|less\s+than\s+or\s+equal\s+to"
    r"|greater\s+than|less\s+than|at\s+least|at\s+most|no\s+more\s+than|no\s+less\s+than"
    r"|minimum\s+of|maximum\s+of)"
    r"\s*(?P<value>[\d,]+(?:\.\d+)?)\s*"
    r"(?P<unit>[A-Za-z\u00b5\u03bc%^/*x0-9.\-]*)",
    re.IGNORECASE,
)
_ULN_RE = re.compile(
    r"(?:(?P<op><=|\u2264|<|>=|\u2265|>)\s*)?(?P<value>[\d.]+)\s*"
    r"(?:x|\u00d7)?\s*(?:the\s*)?(?:upper\s+limit\s+of\s+normal|uln)",
    re.IGNORECASE,
)

_CONDITION_RES: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:confirmed|documented|diagnosed\s+with|diagnosis\s+of|histologically|cytologically)"
        r"\s+(?:a\s+|an\s+)?(?P<term>[a-z][a-z0-9 ,'\-/()]{2,80}?)"
        r"(?=\s*(?:\.|;|,|\band\b|\bor\b|\bwith\b|\bwho\b|\bat\b|$))",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:history\s+of|known)\s+(?P<term>[a-z][a-z0-9 ,'\-/()]{2,80}?)"
        r"(?=\s*(?:\.|;|,|\band\b|\bor\b|\bwho\b|$))",
        re.IGNORECASE,
    ),
)

_TREATMENT_RES: tuple[tuple[re.Pattern[str], CriterionOperator], ...] = (
    (
        re.compile(
            r"(?:must\s+have\s+(?:received|been\s+treated\s+with)|have\s+received|prior|previous)"
            r"\s+(?:treatment|therapy|exposure)?\s*(?:with|to)\s+"
            r"(?P<term>[a-z][a-z0-9 ,'\-/()]{2,80}?)"
            r"(?=\s*(?:\.|;|,|\band\b|\bor\b|\bwithin\b|$))",
            re.IGNORECASE,
        ),
        CriterionOperator.PRESENT,
    ),
    (
        re.compile(
            r"(?:currently\s+(?:receiving|taking|on)|is\s+on|are\s+on)\s+"
            r"(?P<term>[a-z][a-z0-9 ,'\-/()]{2,80}?)"
            r"(?=\s*(?:\.|;|,|\band\b|\bor\b|$))",
            re.IGNORECASE,
        ),
        CriterionOperator.PRESENT,
    ),
    (
        re.compile(
            r"(?:no|without)\s+(?:prior|previous|history\s+of)\s+"
            r"(?:treatment|therapy|exposure)\s+(?:with|to)\s+"
            r"(?P<term>[a-z][a-z0-9 ,'\-/()]{2,80}?)"
            r"(?=\s*(?:\.|;|,|\band\b|\bor\b|$))",
            re.IGNORECASE,
        ),
        CriterionOperator.ABSENT,
    ),
)

# Analyte keyword -> normalized code. Longest keywords are matched first.
_LAB_ANALYTES: dict[str, str] = {
    "hemoglobin a1c": "hba1c",
    "haemoglobin a1c": "hba1c",
    "absolute neutrophil count": "anc",
    "absolute lymphocyte count": "alc",
    "white blood cell": "wbc",
    "platelet count": "platelet_count",
    "neutrophil count": "anc",
    "lymphocyte count": "alc",
    "erythrocyte sedimentation rate": "esr",
    "c-reactive protein": "crp",
    "c reactive protein": "crp",
    "serum creatinine": "creatinine",
    "total bilirubin": "bilirubin",
    "serum bilirubin": "bilirubin",
    "hemoglobin": "hemoglobin",
    "haemoglobin": "hemoglobin",
    "platelets": "platelet_count",
    "platelet": "platelet_count",
    "neutrophils": "anc",
    "neutrophil": "anc",
    "lymphocytes": "alc",
    "lymphocyte": "alc",
    "leukocytes": "wbc",
    "creatinine": "creatinine",
    "bilirubin": "bilirubin",
    "albumin": "albumin",
    "glucose": "glucose",
    "hba1c": "hba1c",
    "egfr": "egfr",
    "gfr": "egfr",
    "wbc": "wbc",
    "anc": "anc",
    "alc": "alc",
    "alt": "alt",
    "sgpt": "alt",
    "ast": "ast",
    "sgot": "ast",
    "inr": "inr",
    "aptt": "aptt",
    "ptt": "aptt",
    "hdl": "hdl",
    "ldl": "ldl",
    "hb": "hemoglobin",
}

_OPERATOR_MAP: dict[str, CriterionOperator] = {
    ">=": CriterionOperator.GREATER_THAN_OR_EQUAL,
    "\u2265": CriterionOperator.GREATER_THAN_OR_EQUAL,
    "greater than or equal to": CriterionOperator.GREATER_THAN_OR_EQUAL,
    "at least": CriterionOperator.GREATER_THAN_OR_EQUAL,
    "no less than": CriterionOperator.GREATER_THAN_OR_EQUAL,
    "minimum of": CriterionOperator.GREATER_THAN_OR_EQUAL,
    ">": CriterionOperator.GREATER_THAN,
    "greater than": CriterionOperator.GREATER_THAN,
    "<=": CriterionOperator.LESS_THAN_OR_EQUAL,
    "\u2264": CriterionOperator.LESS_THAN_OR_EQUAL,
    "less than or equal to": CriterionOperator.LESS_THAN_OR_EQUAL,
    "at most": CriterionOperator.LESS_THAN_OR_EQUAL,
    "no more than": CriterionOperator.LESS_THAN_OR_EQUAL,
    "maximum of": CriterionOperator.LESS_THAN_OR_EQUAL,
    "<": CriterionOperator.LESS_THAN,
    "less than": CriterionOperator.LESS_THAN,
}


def _clean_text(text: str) -> str:
    return _SPACE_RE.sub(" ", text).strip()


def _source_hash(classification: str, original_text: str) -> str:
    payload = f"{classification}:{_clean_text(original_text).lower()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _parse_number(value: str) -> float | None:
    try:
        return float(value.replace(",", ""))
    except (TypeError, ValueError):
        return None


@dataclass
class ExtractedCriterion:
    """A structured criterion ready to be persisted as a ``TrialEligibilityCriterion``."""

    criterion_id: str
    classification: str
    category: str
    original_text: str
    normalized_description: str | None = None
    operator: str = CriterionOperator.UNKNOWN.value
    value_min: float | None = None
    value_max: float | None = None
    value_text: str | None = None
    unit: str | None = None
    unit_normalized: str | None = None
    temporal_condition: str | None = None
    entities: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    extraction_method: str = ExtractionMethod.RULE_BASED.value
    requires_review: bool = True
    evidence_ref: dict[str, Any] = field(default_factory=dict)

    @property
    def source_hash(self) -> str:
        return _source_hash(self.classification, self.original_text)


# ----------------------------------------------------------------------
# Individual rule extractors. Each returns None when it does not apply.
# ----------------------------------------------------------------------
def _extract_age(text: str) -> dict[str, Any] | None:
    match = _AGE_BETWEEN_RE.search(text)
    if match:
        low = _parse_number(match.group("min"))
        high = _parse_number(match.group("max"))
        if low is not None and high is not None and low <= high:
            return {
                "operator": CriterionOperator.BETWEEN.value,
                "value_min": low,
                "value_max": high,
                "unit": "years",
                "unit_normalized": "yr",
            }
    match = _AGE_MIN_RE.search(text)
    if match and match.group("op") not in (None, ""):
        value = _parse_number(match.group("value"))
        if value is not None:
            operator = (
                CriterionOperator.GREATER_THAN.value
                if match.group("op") == ">"
                else CriterionOperator.GREATER_THAN_OR_EQUAL.value
            )
            return {
                "operator": operator,
                "value_min": value,
                "unit": "years",
                "unit_normalized": "yr",
            }
    match = _AGE_MIN_WORDS_RE.search(text)
    if match:
        value = _parse_number(match.group("value"))
        if value is not None:
            return {
                "operator": CriterionOperator.GREATER_THAN_OR_EQUAL.value,
                "value_min": value,
                "unit": "years",
                "unit_normalized": "yr",
            }
    match = _AGE_MAX_RE.search(text)
    if match and match.group("op") not in (None, ""):
        value = _parse_number(match.group("value"))
        if value is not None:
            operator = (
                CriterionOperator.LESS_THAN.value
                if match.group("op") == "<"
                else CriterionOperator.LESS_THAN_OR_EQUAL.value
            )
            return {
                "operator": operator,
                "value_max": value,
                "unit": "years",
                "unit_normalized": "yr",
            }
    match = _AGE_MAX_WORDS_RE.search(text)
    if match:
        value = _parse_number(match.group("value"))
        if value is not None:
            return {
                "operator": CriterionOperator.LESS_THAN_OR_EQUAL.value,
                "value_max": value,
                "unit": "years",
                "unit_normalized": "yr",
            }
    match = _AGE_OVER_RE.search(text)
    if match:
        value = _parse_number(match.group("value"))
        if value is not None:
            return {
                "operator": CriterionOperator.GREATER_THAN.value,
                "value_min": value,
                "unit": "years",
                "unit_normalized": "yr",
            }
    match = _AGE_UNDER_RE.search(text)
    if match:
        value = _parse_number(match.group("value"))
        if value is not None:
            return {
                "operator": CriterionOperator.LESS_THAN.value,
                "value_max": value,
                "unit": "years",
                "unit_normalized": "yr",
            }
    return None


def _extract_sex(text: str) -> dict[str, Any] | None:
    lowered = text.lower()
    male = re.search(r"\bmale\b|\bmen\b|\bman\b", lowered)
    female = re.search(r"\bfemale\b|\bwomen\b|\bwoman\b", lowered)
    # Require an exclusivity cue so we do not turn "men and women" into a restriction.
    exclusive = re.search(
        r"\bonly\b|\bmust\s+be\b|\bexclusively\b|\bno\s+(?:men|women|males|females)\b",
        lowered,
    )
    if male and not female and exclusive:
        return {"value_text": "MALE", "operator": CriterionOperator.EQUAL.value}
    if female and not male and exclusive:
        return {"value_text": "FEMALE", "operator": CriterionOperator.EQUAL.value}
    return None


def _extract_lab(text: str) -> dict[str, Any] | None:
    lowered = text.lower()
    window = ""
    code: str | None = None
    display: str | None = None
    for keyword in sorted(_LAB_ANALYTES, key=len, reverse=True):
        idx = lowered.find(keyword)
        if idx == -1:
            continue
        code = _LAB_ANALYTES[keyword]
        display = keyword
        window = text[idx : idx + 90]
        break
    if code is None:
        return None

    # "X times upper limit of normal" cannot be evaluated without a reference
    # range, so it is preserved for review rather than guessed.
    uln = _ULN_RE.search(window)
    if uln:
        times = _parse_number(uln.group("value"))
        operator = _OPERATOR_MAP.get((uln.group("op") or "<=").lower())
        return {
            "operator": (operator or CriterionOperator.LESS_THAN_OR_EQUAL).value,
            "value_text": f"{times} x ULN" if times is not None else "upper limit of normal",
            "entities": {"analyte": code, "analyte_display": display, "reference_range": "ULN"},
            "confidence": 0.35,
        }

    between = _LAB_BETWEEN_RE.search(window)
    if between:
        low = _parse_number(between.group("min"))
        high = _parse_number(between.group("max"))
        unit = between.group("unit") or None
        if low is not None and high is not None and low <= high:
            return {
                "operator": CriterionOperator.BETWEEN.value,
                "value_min": low,
                "value_max": high,
                "unit": unit,
                "unit_normalized": normalize_unit(unit),
                "entities": {"analyte": code, "analyte_display": display},
            }

    threshold = _LAB_THRESHOLD_RE.search(window)
    if threshold:
        op_token = _SPACE_RE.sub(" ", threshold.group("op").strip().lower())
        operator = _OPERATOR_MAP.get(op_token)
        value = _parse_number(threshold.group("value"))
        unit = threshold.group("unit") or None
        if operator is None or value is None:
            return None
        result: dict[str, Any] = {
            "operator": operator.value,
            "unit": unit,
            "unit_normalized": normalize_unit(unit),
            "entities": {"analyte": code, "analyte_display": display},
        }
        if operator in (
            CriterionOperator.GREATER_THAN,
            CriterionOperator.GREATER_THAN_OR_EQUAL,
        ):
            result["value_min"] = value
        else:
            result["value_max"] = value
        return result
    return None


def _extract_temporal(text: str) -> str | None:
    match = _TEMPORAL_RE.search(text)
    if not match:
        return None
    return f"within_last:{match.group('value')}:{match.group('unit').lower()}"


def _extract_condition(text: str) -> dict[str, Any] | None:
    for pattern in _CONDITION_RES:
        match = pattern.search(text)
        if match:
            term = _clean_text(match.group("term")).strip(" ,;.")
            if len(term) < 3:
                continue
            is_negated = bool(
                re.search(r"\bno\b|\bwithout\b|\bnot\b|\babsence\s+of\b", text[: match.start()],
                          re.IGNORECASE)
            )
            return {
                "operator": (
                    CriterionOperator.ABSENT.value
                    if is_negated
                    else CriterionOperator.PRESENT.value
                ),
                "value_text": term,
                "entities": {"condition": term},
                "confidence": 0.6,
            }
    return None


def _extract_treatment(text: str) -> dict[str, Any] | None:
    for pattern, operator in _TREATMENT_RES:
        match = pattern.search(text)
        if match:
            term = _clean_text(match.group("term")).strip(" ,;.")
            if len(term) < 3:
                continue
            confidence = 0.55 if operator is CriterionOperator.PRESENT else 0.5
            return {
                "operator": operator.value,
                "value_text": term,
                "entities": {"treatment": term},
                "confidence": confidence,
            }
    return None


def _description_for(
    category: str, rule: dict[str, Any], original_text: str
) -> str:
    operator = rule.get("operator")
    unit = rule.get("unit") or ""
    if category == CriterionCategory.AGE.value:
        if operator == CriterionOperator.BETWEEN.value:
            return f"Age between {rule.get('value_min')} and {rule.get('value_max')} years."
        if operator in (
            CriterionOperator.GREATER_THAN.value,
            CriterionOperator.GREATER_THAN_OR_EQUAL.value,
        ):
            return f"Age at least {rule.get('value_min')} years."
        if operator in (
            CriterionOperator.LESS_THAN.value,
            CriterionOperator.LESS_THAN_OR_EQUAL.value,
        ):
            return f"Age at most {rule.get('value_max')} years."
    if category == CriterionCategory.SEX.value and rule.get("value_text"):
        return f"Sex restriction: {rule['value_text']}."
    if category == CriterionCategory.LABORATORY.value:
        analyte = rule.get("entities", {}).get("analyte_display") or rule.get("entities", {}).get(
            "analyte", "laboratory value"
        )
        if operator == CriterionOperator.BETWEEN.value:
            low = rule.get("value_min")
            high = rule.get("value_max")
            return f"{analyte} between {low} and {high} {unit}".strip()
        if operator in (
            CriterionOperator.GREATER_THAN.value,
            CriterionOperator.GREATER_THAN_OR_EQUAL.value,
        ):
            symbol = ">=" if operator == CriterionOperator.GREATER_THAN_OR_EQUAL.value else ">"
            return f"{analyte} {symbol} {rule.get('value_min')} {unit}".strip()
        if operator in (
            CriterionOperator.LESS_THAN.value,
            CriterionOperator.LESS_THAN_OR_EQUAL.value,
        ):
            symbol = "<=" if operator == CriterionOperator.LESS_THAN_OR_EQUAL.value else "<"
            return f"{analyte} {symbol} {rule.get('value_max')} {unit}".strip()
    if category in (
        CriterionCategory.CONDITION.value,
        CriterionCategory.MEDICATION.value,
        CriterionCategory.TREATMENT_HISTORY.value,
    ):
        term = rule.get("value_text")
        if term:
            verb = "Presence of" if operator == CriterionOperator.PRESENT.value else "Absence of"
            return f"{verb} {term}."
    return _clean_text(original_text)


class EligibilityCriteriaExtractor:
    """Turns a trial's published eligibility text into structured criteria."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    # ------------------------------------------------------------------
    def _rule_for(
        self, text: str
    ) -> tuple[str, dict[str, Any], float, str]:
        """Return ``(category, rule, confidence, rule_name)`` for one criterion text."""
        rule = _extract_age(text)
        if rule:
            return CriterionCategory.AGE.value, rule, 0.95, "age"

        rule = _extract_sex(text)
        if rule:
            return CriterionCategory.SEX.value, rule, 0.8, "sex"

        rule = _extract_lab(text)
        if rule:
            confidence = float(rule.pop("confidence", 0.85))
            return CriterionCategory.LABORATORY.value, rule, confidence, "laboratory"

        temporal = _extract_temporal(text)
        rule = _extract_treatment(text)
        if rule:
            if temporal:
                rule["temporal_condition"] = temporal
            confidence = float(rule.pop("confidence", 0.5))
            return CriterionCategory.TREATMENT_HISTORY.value, rule, confidence, "treatment_history"

        rule = _extract_condition(text)
        if rule:
            confidence = float(rule.pop("confidence", 0.55))
            return CriterionCategory.CONDITION.value, rule, confidence, "condition"

        return CriterionCategory.UNPARSED.value, {}, 0.0, "unparsed"

    def _build(
        self,
        *,
        text: str,
        classification: str,
        criterion_id: str,
        source_field: str,
        index: int,
        registry_derived: bool = False,
    ) -> ExtractedCriterion:
        category, rule, confidence, rule_name = self._rule_for(text)
        if registry_derived:
            confidence = 0.98
        requires_review = confidence < self.settings.eligibility_min_confidence

        criterion = ExtractedCriterion(
            criterion_id=criterion_id,
            classification=classification,
            category=category,
            original_text=_clean_text(text),
            normalized_description=_description_for(category, rule, text),
            operator=str(rule.get("operator") or CriterionOperator.UNKNOWN.value),
            value_min=rule.get("value_min"),
            value_max=rule.get("value_max"),
            value_text=rule.get("value_text"),
            unit=rule.get("unit"),
            unit_normalized=rule.get("unit_normalized"),
            temporal_condition=rule.get("temporal_condition"),
            entities=dict(rule.get("entities") or {}),
            confidence=round(confidence, 4),
            extraction_method=ExtractionMethod.RULE_BASED.value,
            requires_review=requires_review,
            evidence_ref={
                "source_field": source_field,
                "index": index,
                "rule": rule_name,
            },
        )
        if category == CriterionCategory.UNPARSED.value:
            criterion.evidence_ref["note"] = (
                "No reliable structured interpretation; preserved verbatim for human review."
            )
        return criterion

    # ------------------------------------------------------------------
    def extract(
        self,
        trial: Any,
        *,
        use_llm: bool = False,
        limit: int | None = None,
        llm: Any | None = None,
    ) -> list[ExtractedCriterion]:
        """Extract structured criteria for a trial.

        ``trial`` is any object exposing the standard normalized attributes
        (``inclusion_criteria``, ``exclusion_criteria``, ``eligibility_criteria_raw``,
        ``minimum_age``, ``maximum_age``, ``sex``).
        """
        inclusion_texts = list(getattr(trial, "inclusion_criteria", None) or [])
        exclusion_texts = list(getattr(trial, "exclusion_criteria", None) or [])
        raw_text = getattr(trial, "eligibility_criteria_raw", None)
        if not inclusion_texts and not exclusion_texts and raw_text:
            inclusion_texts, exclusion_texts = parse_eligibility_criteria(raw_text)

        criteria: list[ExtractedCriterion] = []
        for classification, texts, prefix, source_field in (
            (CriterionClassification.INCLUSION.value, inclusion_texts, "INC", "inclusion_criteria"),
            (CriterionClassification.EXCLUSION.value, exclusion_texts, "EXC", "exclusion_criteria"),
        ):
            for index, text in enumerate(texts, start=1):
                cleaned = _clean_text(text or "")
                if not cleaned:
                    continue
                criteria.append(
                    self._build(
                        text=cleaned,
                        classification=classification,
                        criterion_id=f"{prefix}-{index}",
                        source_field=source_field,
                        index=index,
                    )
                )

        # Registry-provided structured age/sex fields are added only when the
        # free text did not already yield a criterion of that category, so the
        # same restriction is never double-counted.
        if not any(item.category == CriterionCategory.AGE.value for item in criteria):
            registry_age = self._registry_age_criterion(trial)
            if registry_age is not None:
                criteria.append(registry_age)
        if not any(item.category == CriterionCategory.SEX.value for item in criteria):
            registry_sex = self._registry_sex_criterion(trial)
            if registry_sex is not None:
                criteria.append(registry_sex)

        if limit is not None:
            criteria = criteria[:limit]

        if (
            use_llm
            and llm is not None
            and self.settings.eligibility_llm_enabled
        ):
            criteria = self._apply_llm(trial, criteria, llm)

        return criteria

    # ------------------------------------------------------------------
    def _registry_age_criterion(self, trial: Any) -> ExtractedCriterion | None:
        minimum = _parse_age_field(getattr(trial, "minimum_age", None))
        maximum = _parse_age_field(getattr(trial, "maximum_age", None))
        if minimum is None and maximum is None:
            return None
        if minimum is not None and maximum is not None:
            operator = CriterionOperator.BETWEEN.value
        elif minimum is not None:
            operator = CriterionOperator.GREATER_THAN_OR_EQUAL.value
        else:
            operator = CriterionOperator.LESS_THAN_OR_EQUAL.value
        original = (
            "Registry age eligibility: "
            f"minimum {getattr(trial, 'minimum_age', None)!r}, "
            f"maximum {getattr(trial, 'maximum_age', None)!r}."
        )
        return ExtractedCriterion(
            criterion_id="INC-AGE-REG",
            classification=CriterionClassification.INCLUSION.value,
            category=CriterionCategory.AGE.value,
            original_text=_clean_text(original),
            normalized_description=_description_for(
                CriterionCategory.AGE.value,
                {"operator": operator, "value_min": minimum, "value_max": maximum},
                original,
            ),
            operator=operator,
            value_min=minimum,
            value_max=maximum,
            unit="years",
            unit_normalized="yr",
            entities={"registry_derived": True},
            confidence=0.98,
            extraction_method=ExtractionMethod.RULE_BASED.value,
            requires_review=False,
            evidence_ref={
                "source_field": "minimum_age/maximum_age",
                "index": 0,
                "rule": "registry_age",
            },
        )

    def _registry_sex_criterion(self, trial: Any) -> ExtractedCriterion | None:
        raw = str(getattr(trial, "sex", None) or "").strip().upper()
        if raw not in {"MALE", "FEMALE"}:
            return None
        original = f"Registry sex eligibility: {raw.lower()} participants only."
        return ExtractedCriterion(
            criterion_id="INC-SEX-REG",
            classification=CriterionClassification.INCLUSION.value,
            category=CriterionCategory.SEX.value,
            original_text=original,
            normalized_description=f"Sex restriction: {raw}.",
            operator=CriterionOperator.EQUAL.value,
            value_text=raw,
            entities={"registry_derived": True},
            confidence=0.98,
            extraction_method=ExtractionMethod.RULE_BASED.value,
            requires_review=False,
            evidence_ref={"source_field": "sex", "index": 0, "rule": "registry_sex"},
        )

    # ------------------------------------------------------------------
    def _apply_llm(
        self, trial: Any, criteria: list[ExtractedCriterion], llm: Any
    ) -> list[ExtractedCriterion]:
        """Optionally refine criteria the deterministic rules could not parse.

        The LLM is only consulted for criteria that would otherwise require
        review, is capped by ``eligibility_llm_max_criteria``, and its output is
        validated by the LLM service before being applied. Any failure leaves the
        original, deterministic criterion untouched.
        """
        budget = self.settings.eligibility_llm_max_criteria
        if budget <= 0:
            return criteria
        used = 0
        refined: list[ExtractedCriterion] = []
        for criterion in criteria:
            if used >= budget or not criterion.requires_review:
                refined.append(criterion)
                continue
            used += 1
            try:
                interpretation = llm.interpret_criterion(criterion.original_text)
            except Exception as exc:  # never let an LLM failure break extraction
                logger.warning("LLM criterion interpretation failed; keeping rule-based result.")
                logger.debug("LLM interpretation error: %s", exc)
                refined.append(criterion)
                continue
            if interpretation is None:
                refined.append(criterion)
                continue
            candidate = interpretation.to_extracted_criterion(
                criterion_id=criterion.criterion_id,
                classification=criterion.classification,
                original_text=criterion.original_text,
                min_confidence=self.settings.eligibility_min_confidence,
            )
            refined.append(candidate or criterion)
        return refined


def _parse_age_field(value: Any) -> float | None:
    if not value:
        return None
    match = re.search(r"\d{1,3}", str(value))
    if not match:
        return None
    return float(match.group(0))


__all__ = [
    "EXTRACTION_VERSION",
    "EligibilityCriteriaExtractor",
    "ExtractedCriterion",
]
