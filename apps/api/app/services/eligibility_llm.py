"""Optional LLM-assisted interpretation of complex natural-language criteria.

This layer is **disabled by default** and strictly scoped: the model is asked
only to *interpret one registry criterion* into a structured form. It is never
asked — and must never be allowed — to decide a patient's clinical eligibility.

Safety contract enforced here:

- Structured, Pydantic-validated output; malformed or unsupported responses are
  rejected (``LLMResponseError``) and the caller keeps the deterministic result.
- The response schema has **no field in which the model could invent a patient
  fact**; the model may only reference the criterion, report its interpretation,
  list the information it needs, and cite the criterion text as evidence.
- Every interpretation records the model, the confidence, the evidence and the
  missing information it identified, so it can be audited against the preserved
  original criterion.
- A confidence below the configured threshold is rejected, leaving the
  criterion for human review rather than force-fitting a structure.

The original registry criterion text is always retained by the caller.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import Settings, get_settings
from app.models.enums import (
    CriterionCategory,
    CriterionOperator,
    ExtractionMethod,
)

logger = logging.getLogger(__name__)


class LLMConfigError(RuntimeError):
    """Raised when the LLM interpreter is requested but not configured."""


class LLMResponseError(RuntimeError):
    """Raised when the LLM returns a malformed or unsupported response."""


class LLMCriterionInterpretation(BaseModel):
    """Validated, structured interpretation of a single criterion.

    Deliberately has no patient-fact fields: the model cannot introduce a
    patient fact because the schema provides nowhere to put one.
    """

    model_config = ConfigDict(extra="forbid")

    category: str = Field(description="One of the CriterionCategory values, or UNPARSED.")
    operator: str = Field(description="One of the CriterionOperator values.")
    value_min: float | None = None
    value_max: float | None = None
    value_text: str | None = None
    unit: str | None = None
    temporal_condition: str | None = None
    entities: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0)
    missing_information: list[str] = Field(
        default_factory=list,
        description="Information that would be required to evaluate this criterion.",
    )
    evidence: list[str] = Field(
        default_factory=list,
        description="Verbatim spans from the criterion text that support the interpretation.",
    )
    reasoning: str | None = Field(default=None, max_length=1000)


@dataclass
class LLMInterpretation:
    """A validated interpretation plus the model provenance for auditing."""

    payload: LLMCriterionInterpretation
    model: str | None

    def to_extracted_criterion(
        self,
        *,
        criterion_id: str,
        classification: str,
        original_text: str,
        min_confidence: float,
    ) -> Any | None:
        """Convert to an :class:`ExtractedCriterion`, or ``None`` if unsupported.

        Returns ``None`` when the model produced a category/operator TrialBridge
        does not recognise or when its confidence is below the configured
        threshold — in both cases the caller keeps the deterministic result
        rather than accepting a doubtful structure.
        """
        # Imported lazily to avoid a circular import with the extractor.
        from app.services.criteria_extraction import ExtractedCriterion

        category = self.payload.category.strip().upper()
        operator = self.payload.operator.strip().upper()
        if category not in CriterionCategory._value2member_map_:
            return None
        if operator not in CriterionOperator._value2member_map_:
            return None
        if self.payload.confidence < min_confidence:
            return None
        return ExtractedCriterion(
            criterion_id=criterion_id,
            classification=classification,
            category=category,
            original_text=original_text,
            normalized_description=None,
            operator=operator,
            value_min=self.payload.value_min,
            value_max=self.payload.value_max,
            value_text=self.payload.value_text,
            unit=self.payload.unit,
            unit_normalized=None,
            temporal_condition=self.payload.temporal_condition,
            entities=dict(self.payload.entities or {}),
            confidence=round(self.payload.confidence, 4),
            extraction_method=ExtractionMethod.LLM_ASSISTED.value,
            requires_review=False,
            evidence_ref={
                "source_field": "llm_interpretation",
                "index": 0,
                "rule": "llm_assisted",
                "model": self.model,
                "evidence": list(self.payload.evidence),
                "missing_information": list(self.payload.missing_information),
                "reasoning": self.payload.reasoning,
            },
        )


_SYSTEM_PROMPT = (
    "You interpret ONE published clinical trial eligibility criterion into a "
    "structured form. You must NOT decide whether any patient is eligible, and "
    "you must NOT invent or assume clinical facts. Interpret only what the "
    "criterion text explicitly states. If the text cannot be interpreted "
    "reliably, respond with category \"UNPARSED\". Respond with a single JSON "
    "object matching the requested schema and nothing else."
)


class EligibilityLLMClient:
    """Provider-configurable client for the optional LLM interpreter."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> EligibilityLLMClient:
        return cls(settings or get_settings())

    # ------------------------------------------------------------------
    def is_configured(self) -> bool:
        settings = self.settings
        return bool(
            settings.eligibility_llm_enabled
            and settings.eligibility_llm_provider == "openai_compatible"
            and settings.eligibility_llm_model
            and settings.eligibility_llm_base_url
        )

    def _require_configured(self) -> None:
        if not self.is_configured():
            raise LLMConfigError(
                "LLM-assisted interpretation is not enabled or not configured."
            )

    # ------------------------------------------------------------------
    def _build_prompt(self, criterion_text: str, patient_facts: list[str] | None) -> str:
        schema = {
            "category": "CriterionCategory value or UNPARSED",
            "operator": "CriterionOperator value",
            "value_min": "number or null",
            "value_max": "number or null",
            "value_text": "string or null",
            "unit": "string or null",
            "temporal_condition": "string or null",
            "entities": "object of simple key/value pairs",
            "confidence": "number between 0 and 1",
            "missing_information": ["information required to evaluate this criterion"],
            "evidence": ["verbatim spans from the criterion text"],
            "reasoning": "short explanation",
        }
        lines = [
            "Criterion text:",
            criterion_text,
        ]
        if patient_facts:
            lines.append("")
            lines.append(
                "The following patient facts are provided only as context for the "
                "interpretation. They are not part of the criterion and must not be "
                "copied into the output:"
            )
            lines.extend(f"- {fact}" for fact in patient_facts)
        lines.append("")
        lines.append("Respond with JSON matching this schema:")
        lines.append(json.dumps(schema))
        return "\n".join(lines)

    def interpret_criterion(
        self,
        criterion_text: str,
        *,
        patient_facts: list[str] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMInterpretation | None:
        """Interpret one criterion. Returns ``None`` for empty input.

        Raises:
            LLMConfigError: the interpreter is not enabled/configured.
            LLMResponseError: the provider returned malformed or unsupported JSON.
        """
        text = (criterion_text or "").strip()
        if not text:
            return None
        self._require_configured()

        import httpx  # imported lazily; only required when the LLM layer is on

        timeout = timeout_seconds or self.settings.eligibility_llm_timeout_seconds
        url = self.settings.eligibility_llm_base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.settings.eligibility_llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.eligibility_llm_api_key}"
        body = {
            "model": self.settings.eligibility_llm_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": self._build_prompt(text, patient_facts)},
            ],
        }

        response = httpx.post(url, headers=headers, json=body, timeout=timeout)
        response.raise_for_status()
        content = self._extract_content(response.json())
        payload = self._validate(content)
        return LLMInterpretation(payload=payload, model=self.settings.eligibility_llm_model)

    # ------------------------------------------------------------------
    @staticmethod
    def _extract_content(response_json: Any) -> str:
        try:
            content = response_json["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMResponseError("LLM response did not contain message content.") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("LLM response content was empty.")
        return content

    @staticmethod
    def _validate(content: str) -> LLMCriterionInterpretation:
        try:
            return LLMCriterionInterpretation.model_validate_json(content)
        except ValidationError as exc:
            raise LLMResponseError(f"LLM returned malformed structured output: {exc}") from exc
        except ValueError as exc:
            raise LLMResponseError("LLM returned invalid JSON.") from exc


__all__ = [
    "EligibilityLLMClient",
    "LLMConfigError",
    "LLMCriterionInterpretation",
    "LLMInterpretation",
    "LLMResponseError",
]
