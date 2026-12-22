"""Tests for the Phase 05 patient eligibility intelligence engine.

Covers patient-profile validation, deterministic three-state criterion
evaluation (MATCH / DOES_NOT_MATCH / UNKNOWN), unit conversion, criteria
extraction, the optional LLM interpretation layer, the matching workflow,
evaluation history, and access control.

All fixtures are synthetic. No real patient information is used anywhere, and
the suite explicitly asserts that missing information is never turned into a
positive match.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest
from app.api.deps import get_hybrid_search_service
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.main import app
from app.models.enums import (
    CriterionCategory,
    CriterionClassification,
    CriterionOperator,
    EvaluationMethod,
    EvaluationOutcome,
    ExtractionMethod,
    FactConfidence,
    FactSource,
    FactStatus,
    PatientFactType,
)
from app.models.trial import Trial
from app.schemas.patient import PatientFactCreate, PatientProfileCreate
from app.services.criteria_extraction import EligibilityCriteriaExtractor
from app.services.eligibility_evaluator import build_patient_context, evaluate_criterion
from app.services.eligibility_llm import (
    EligibilityLLMClient,
    LLMConfigError,
    LLMCriterionInterpretation,
    LLMInterpretation,
    LLMResponseError,
)
from app.services.eligibility_matching_service import (
    EligibilityMatchingError,
    EligibilityMatchingService,
)
from app.services.patient_service import PatientProfileService
from fastapi.testclient import TestClient
from sqlalchemy import select

from tests.fixtures.semantic import make_trial

PATIENT_HEADERS = {"X-Patient-API-Key": "test-patient-key"}
ADMIN_HEADERS = {"X-Admin-API-Key": "test-secret-admin-key"}
NOW = datetime(2026, 12, 23, 12, 0, 0)


# ----------------------------------------------------------------------
# Lightweight builder helpers (no real patient data)
# ----------------------------------------------------------------------
def _profile(**overrides) -> SimpleNamespace:
    base = dict(
        id="profile-1",
        age_years=None,
        date_of_birth=None,
        sex=None,
        country=None,
        city=None,
        region=None,
        source=FactSource.SYNTHETIC.value,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _fact(**overrides) -> SimpleNamespace:
    base = dict(
        id="fact-1",
        fact_type=PatientFactType.LABORATORY.value,
        code=None,
        display=None,
        status=FactStatus.ACTIVE.value,
        value_numeric=None,
        value_text=None,
        unit=None,
        unit_normalized=None,
        onset_date=None,
        duration_days=None,
        measured_at=None,
        source=FactSource.SYNTHETIC.value,
        confidence=FactConfidence.CERTAIN.value,
        recorded_at=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _criterion(**overrides) -> SimpleNamespace:
    base = dict(
        criterion_id="INC-1",
        classification=CriterionClassification.INCLUSION.value,
        category=CriterionCategory.AGE.value,
        original_text="synthetic criterion",
        normalized_description=None,
        operator=CriterionOperator.UNKNOWN.value,
        value_min=None,
        value_max=None,
        value_text=None,
        unit=None,
        unit_normalized=None,
        temporal_condition=None,
        entities={},
        confidence=0.9,
        extraction_method=ExtractionMethod.RULE_BASED.value,
        requires_review=False,
        evidence_ref={},
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _trial_ns(**overrides) -> SimpleNamespace:
    base = dict(
        inclusion_criteria=[],
        exclusion_criteria=[],
        eligibility_criteria_raw=None,
        minimum_age=None,
        maximum_age=None,
        sex=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _context(profile: SimpleNamespace, *facts: SimpleNamespace):
    return build_patient_context(profile, list(facts))


# ----------------------------------------------------------------------
# Deterministic evaluation: age
# ----------------------------------------------------------------------
def test_age_between_matches() -> None:
    result = evaluate_criterion(
        _criterion(operator=CriterionOperator.BETWEEN.value, value_min=18, value_max=65),
        _context(_profile(age_years=30)),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.MATCH.value
    assert result.method == EvaluationMethod.DETERMINISTIC.value


def test_age_between_does_not_match_when_out_of_range() -> None:
    result = evaluate_criterion(
        _criterion(operator=CriterionOperator.BETWEEN.value, value_min=18, value_max=65),
        _context(_profile(age_years=72)),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.DOES_NOT_MATCH.value


def test_age_missing_is_unknown_and_never_match() -> None:
    result = evaluate_criterion(
        _criterion(operator=CriterionOperator.BETWEEN.value, value_min=18, value_max=65),
        _context(_profile()),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.UNKNOWN.value
    assert result.outcome != EvaluationOutcome.MATCH.value
    assert result.missing_information


def test_age_from_date_of_birth() -> None:
    from datetime import date

    result = evaluate_criterion(
        _criterion(
            operator=CriterionOperator.GREATER_THAN_OR_EQUAL.value, value_min=18
        ),
        _context(_profile(date_of_birth=date(2000, 6, 1))),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.MATCH.value


# ----------------------------------------------------------------------
# Deterministic evaluation: laboratory thresholds and units
# ----------------------------------------------------------------------
def _hemoglobin_criterion(**overrides) -> SimpleNamespace:
    base = dict(
        category=CriterionCategory.LABORATORY.value,
        operator=CriterionOperator.GREATER_THAN_OR_EQUAL.value,
        value_min=9.0,
        unit="g/dL",
        unit_normalized="g/dL",
        entities={"analyte": "hemoglobin", "analyte_display": "hemoglobin"},
    )
    base.update(overrides)
    return _criterion(**base)


def test_lab_threshold_match() -> None:
    fact = _fact(
        code="hemoglobin",
        value_numeric=10.5,
        unit="g/dL",
        unit_normalized="g/dL",
        measured_at=NOW,
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.MATCH.value


def test_lab_threshold_does_not_match() -> None:
    fact = _fact(
        code="hemoglobin",
        value_numeric=8.0,
        unit="g/dL",
        unit_normalized="g/dL",
        measured_at=NOW,
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.DOES_NOT_MATCH.value


def test_lab_threshold_converts_compatible_units() -> None:
    # 100 g/L equals 10 g/dL, which satisfies >= 9 g/dL.
    fact = _fact(
        code="hemoglobin",
        value_numeric=100.0,
        unit="g/L",
        unit_normalized="g/L",
        measured_at=NOW,
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.MATCH.value
    assert result.comparison["patient_value"] == pytest.approx(10.0)


def test_lab_threshold_incompatible_units_is_unknown() -> None:
    # A count-concentration unit cannot be compared with a mass-concentration criterion.
    fact = _fact(
        code="hemoglobin",
        value_numeric=10.5,
        unit="10^9/L",
        unit_normalized="10^9/L",
        measured_at=NOW,
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_lab_threshold_unrecognized_unit_is_unknown() -> None:
    fact = _fact(
        code="hemoglobin",
        value_numeric=10.5,
        unit="mmol/L",
        unit_normalized=None,
        measured_at=NOW,
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_lab_threshold_outdated_result_is_unknown() -> None:
    fact = _fact(
        code="hemoglobin",
        value_numeric=10.5,
        unit="g/dL",
        unit_normalized="g/dL",
        measured_at=datetime(2025, 1, 1),
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_lab_threshold_unreliable_confidence_is_unknown() -> None:
    fact = _fact(
        code="hemoglobin",
        value_numeric=10.5,
        unit="g/dL",
        unit_normalized="g/dL",
        measured_at=NOW,
        confidence=FactConfidence.UNCERTAIN.value,
    )
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_lab_threshold_missing_result_is_unknown() -> None:
    result = evaluate_criterion(_hemoglobin_criterion(), _context(_profile()), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


# ----------------------------------------------------------------------
# Deterministic evaluation: condition presence and exclusion inversion
# ----------------------------------------------------------------------
def _condition_criterion(**overrides) -> SimpleNamespace:
    base = dict(
        category=CriterionCategory.CONDITION.value,
        operator=CriterionOperator.PRESENT.value,
        value_text="type 2 diabetes mellitus",
        entities={"condition": "type 2 diabetes mellitus"},
    )
    base.update(overrides)
    return _criterion(**base)


def _condition_fact(**overrides) -> SimpleNamespace:
    base = dict(
        fact_type=PatientFactType.CONDITION.value,
        code="Type 2 Diabetes Mellitus",
        display="Type 2 Diabetes Mellitus",
    )
    base.update(overrides)
    return _fact(**base)


def test_inclusion_condition_confirmed_matches() -> None:
    result = evaluate_criterion(
        _condition_criterion(), _context(_profile(), _condition_fact()), now=NOW
    )
    assert result.outcome == EvaluationOutcome.MATCH.value


def test_inclusion_condition_absent_record_is_unknown_not_match() -> None:
    # Silence must never become a match or a negative finding.
    result = evaluate_criterion(_condition_criterion(), _context(_profile()), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_exclusion_condition_confirmed_does_not_match() -> None:
    result = evaluate_criterion(
        _condition_criterion(classification=CriterionClassification.EXCLUSION.value),
        _context(_profile(), _condition_fact()),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.DOES_NOT_MATCH.value


def test_exclusion_condition_absent_record_is_unknown() -> None:
    result = evaluate_criterion(
        _condition_criterion(classification=CriterionClassification.EXCLUSION.value),
        _context(_profile()),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_condition_unconfirmed_status_is_unknown() -> None:
    fact = _condition_fact(status=FactStatus.UNKNOWN.value)
    result = evaluate_criterion(_condition_criterion(), _context(_profile(), fact), now=NOW)
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


# ----------------------------------------------------------------------
# Ambiguous / unsupported criteria
# ----------------------------------------------------------------------
def test_requires_review_criterion_is_unknown_and_human_review() -> None:
    result = evaluate_criterion(
        _criterion(requires_review=True), _context(_profile(age_years=30)), now=NOW
    )
    assert result.outcome == EvaluationOutcome.UNKNOWN.value
    assert result.method == EvaluationMethod.HUMAN_REVIEW_REQUIRED.value


def test_unparsed_category_is_unknown() -> None:
    result = evaluate_criterion(
        _criterion(category=CriterionCategory.UNPARSED.value),
        _context(_profile(age_years=30)),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.UNKNOWN.value


def test_unsupported_category_is_unknown() -> None:
    result = evaluate_criterion(
        _criterion(category=CriterionCategory.GEOGRAPHY.value),
        _context(_profile(age_years=30)),
        now=NOW,
    )
    assert result.outcome == EvaluationOutcome.UNKNOWN.value
    assert result.method == EvaluationMethod.UNSUPPORTED.value


# ----------------------------------------------------------------------
# Criteria extraction
# ----------------------------------------------------------------------
def test_extract_age_range() -> None:
    extractor = EligibilityCriteriaExtractor(Settings(app_env="test"))
    criteria = extractor.extract(
        _trial_ns(inclusion_criteria=["Participants must be between 18 and 65 years of age."])
    )
    assert len(criteria) == 1
    criterion = criteria[0]
    assert criterion.category == CriterionCategory.AGE.value
    assert criterion.classification == CriterionClassification.INCLUSION.value
    assert criterion.operator == CriterionOperator.BETWEEN.value
    assert criterion.value_min == 18
    assert criterion.value_max == 65
    assert criterion.requires_review is False
    # The original registry text is never discarded.
    assert criterion.original_text == "Participants must be between 18 and 65 years of age."


def test_extract_registry_age_and_sex_fields() -> None:
    extractor = EligibilityCriteriaExtractor(Settings(app_env="test"))
    criteria = extractor.extract(
        _trial_ns(minimum_age="18 Years", maximum_age="65 Years", sex="MALE")
    )
    ids = {criterion.criterion_id for criterion in criteria}
    assert {"INC-AGE-REG", "INC-SEX-REG"} <= ids
    age = next(criterion for criterion in criteria if criterion.criterion_id == "INC-AGE-REG")
    assert age.operator == CriterionOperator.BETWEEN.value
    assert (age.value_min, age.value_max) == (18, 65)


def test_extract_ambiguous_criterion_is_preserved_for_review() -> None:
    extractor = EligibilityCriteriaExtractor(Settings(app_env="test"))
    text = "Must be able to provide informed consent."
    criteria = extractor.extract(_trial_ns(inclusion_criteria=[text]))
    assert len(criteria) == 1
    criterion = criteria[0]
    assert criterion.category == CriterionCategory.UNPARSED.value
    assert criterion.requires_review is True
    assert criterion.original_text == text


def test_extract_uln_criterion_requires_review() -> None:
    extractor = EligibilityCriteriaExtractor(Settings(app_env="test"))
    criteria = extractor.extract(
        _trial_ns(inclusion_criteria=["Serum creatinine <= 1.5 x upper limit of normal."])
    )
    assert criteria[0].category == CriterionCategory.LABORATORY.value
    # "x ULN" cannot be evaluated without a reference range -> kept for review.
    assert criteria[0].requires_review is True


def test_extract_exclusion_classification() -> None:
    extractor = EligibilityCriteriaExtractor(Settings(app_env="test"))
    criteria = extractor.extract(
        _trial_ns(exclusion_criteria=["Participants with a history of diabetic ketoacidosis."])
    )
    assert criteria[0].classification == CriterionClassification.EXCLUSION.value
    assert criteria[0].criterion_id == "EXC-1"


# ----------------------------------------------------------------------
# Optional LLM interpretation layer
# ----------------------------------------------------------------------
class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError("http error")

    def json(self) -> dict:
        return self._payload


def _llm_settings(**overrides) -> Settings:
    base = dict(
        app_env="test",
        eligibility_llm_enabled=True,
        eligibility_llm_provider="openai_compatible",
        eligibility_llm_model="test-model",
        eligibility_llm_base_url="http://localhost:9999",
        eligibility_llm_api_key="secret",
    )
    base.update(overrides)
    return Settings(**base)


def _mock_llm_content(monkeypatch, content: str) -> None:
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: _FakeResponse(
            {"choices": [{"message": {"content": content}}]}
        ),
    )


def test_llm_disabled_is_not_configured() -> None:
    client = EligibilityLLMClient(Settings(app_env="test", eligibility_llm_enabled=False))
    assert client.is_configured() is False
    with pytest.raises(LLMConfigError):
        client.interpret_criterion("Participants must be adults.")


def test_llm_valid_response_is_accepted(monkeypatch) -> None:
    _mock_llm_content(
        monkeypatch,
        json.dumps({"category": "AGE", "operator": "BETWEEN", "value_min": 18, "value_max": 65,
                    "confidence": 0.9, "evidence": ["18 and 65 years"]}),
    )
    client = EligibilityLLMClient(_llm_settings())
    interpretation = client.interpret_criterion("Participants must be between 18 and 65 years.")
    assert interpretation is not None
    criterion = interpretation.to_extracted_criterion(
        criterion_id="INC-1",
        classification=CriterionClassification.INCLUSION.value,
        original_text="Participants must be between 18 and 65 years.",
        min_confidence=0.5,
    )
    assert criterion is not None
    assert criterion.extraction_method == ExtractionMethod.LLM_ASSISTED.value


def test_llm_malformed_json_is_rejected(monkeypatch) -> None:
    _mock_llm_content(monkeypatch, "{not valid json")
    with pytest.raises(LLMResponseError):
        EligibilityLLMClient(_llm_settings()).interpret_criterion("Some criterion.")


def test_llm_missing_content_is_rejected(monkeypatch) -> None:
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _FakeResponse({"choices": []}))
    with pytest.raises(LLMResponseError):
        EligibilityLLMClient(_llm_settings()).interpret_criterion("Some criterion.")


def test_llm_cannot_invent_patient_facts(monkeypatch) -> None:
    # The schema forbids extra fields: an attempted invented patient fact is rejected.
    _mock_llm_content(
        monkeypatch,
        json.dumps({"category": "AGE", "operator": "BETWEEN", "confidence": 0.9,
                    "invented_patient_age": 42}),
    )
    with pytest.raises(LLMResponseError):
        EligibilityLLMClient(_llm_settings()).interpret_criterion("Participants must be adults.")


def test_llm_low_confidence_is_not_applied() -> None:
    interpretation = LLMInterpretation(
        payload=LLMCriterionInterpretation(category="AGE", operator="BETWEEN", confidence=0.2),
        model="test-model",
    )
    criterion = interpretation.to_extracted_criterion(
        criterion_id="INC-1",
        classification=CriterionClassification.INCLUSION.value,
        original_text="text",
        min_confidence=0.5,
    )
    assert criterion is None


def test_llm_unknown_category_is_not_applied() -> None:
    interpretation = LLMInterpretation(
        payload=LLMCriterionInterpretation(category="NONSENSE", operator="EQUALS", confidence=0.9),
        model="test-model",
    )
    assert (
        interpretation.to_extracted_criterion(
            criterion_id="INC-1",
            classification=CriterionClassification.INCLUSION.value,
            original_text="text",
            min_confidence=0.5,
        )
        is None
    )


# ----------------------------------------------------------------------
# Matching workflow (service level)
# ----------------------------------------------------------------------
class _StubHybrid:
    """Returns every stored trial so the deterministic pipeline is exercised."""

    def __init__(self, session) -> None:
        self._session = session

    def search(self, query, *, limit=None, filters=None) -> SimpleNamespace:
        trials = list(self._session.execute(select(Trial)).scalars().all())
        candidates = [
            SimpleNamespace(
                trial=trial,
                final_score=1.0 / (61 + index),
                rrf_score=1.0 / (61 + index),
                bm25_rank=index + 1,
                semantic_rank=None,
            )
            for index, trial in enumerate(trials)
        ]
        return SimpleNamespace(
            candidates=candidates,
            diagnostics=SimpleNamespace(
                partial=False, component_status={"bm25": "ok", "semantic": "stubbed"}
            ),
        )


def _seed_trial(db_session, *, registry_id: str) -> Trial:
    trial = make_trial(
        db_session,
        registry_id=registry_id,
        official_title="Phase 2 Study of Compound Z in Type 2 Diabetes Mellitus",
        conditions=["Type 2 Diabetes Mellitus"],
        recruitment_status="RECRUITING",
        locations=[("Mumbai", "India")],
    )
    trial.inclusion_criteria = [
        "Participants must be between 18 and 65 years of age.",
        "Confirmed diagnosis of type 2 diabetes mellitus.",
    ]
    trial.exclusion_criteria = ["Participants with a history of diabetic ketoacidosis."]
    db_session.commit()
    return trial


def _profile_payload(*, age_years=None, with_condition=True) -> PatientProfileCreate:
    facts = []
    if with_condition:
        facts.append(
            PatientFactCreate(
                fact_type=PatientFactType.CONDITION,
                code="Type 2 Diabetes Mellitus",
                display="Type 2 Diabetes Mellitus",
                status=FactStatus.ACTIVE,
                source=FactSource.SYNTHETIC,
                confidence=FactConfidence.CERTAIN,
            )
        )
    return PatientProfileCreate(display_label="Synthetic Patient", age_years=age_years, facts=facts)


def _matching_service(db_session, settings) -> EligibilityMatchingService:
    return EligibilityMatchingService(db_session, settings, hybrid=_StubHybrid(db_session))


def test_match_returns_explainable_results(db_session, test_settings) -> None:
    _seed_trial(db_session, registry_id="NCT90000001")
    patient_service = PatientProfileService(db_session, test_settings)
    profile = patient_service.create_profile(_profile_payload(age_years=30))

    service = _matching_service(db_session, test_settings)
    response = service.match(profile.id, query="type 2 diabetes")

    assert response.total_trials_evaluated == 1
    result = response.results[0]
    assert result.registry_id == "NCT90000001"
    assert result.total_inclusion == 2
    assert result.total_exclusion == 1
    assert result.match_count == 2
    assert result.does_not_match_count == 0
    assert result.unknown_count == 1
    # An UNKNOWN criterion means more information is required, not a match.
    assert "Additional information is required" in result.summary_message
    assert all(criterion.original_text for criterion in result.criteria)
    assert result.evaluated_at is not None


def test_match_does_not_match_when_age_out_of_range(db_session, test_settings) -> None:
    _seed_trial(db_session, registry_id="NCT90000002")
    patient_service = PatientProfileService(db_session, test_settings)
    profile = patient_service.create_profile(_profile_payload(age_years=70))

    response = _matching_service(db_session, test_settings).match(profile.id)
    result = response.results[0]
    assert result.does_not_match_count >= 1
    assert "inconsistent" in result.summary_message.lower()


def test_match_missing_information_is_never_a_positive_match(db_session, test_settings) -> None:
    _seed_trial(db_session, registry_id="NCT90000003")
    patient_service = PatientProfileService(db_session, test_settings)
    # No age and no facts at all.
    profile = patient_service.create_profile(_profile_payload(with_condition=False))

    response = _matching_service(db_session, test_settings).match(profile.id)
    result = response.results[0]
    assert result.match_count == 0
    assert result.unknown_count == result.total_inclusion + result.total_exclusion
    assert result.summary_message.startswith("Additional information is required")
    assert response.missing_information


def test_match_requires_existing_profile(db_session, test_settings) -> None:
    service = _matching_service(db_session, test_settings)
    with pytest.raises(EligibilityMatchingError):
        service.match("does-not-exist")


def test_evaluation_history_is_preserved(db_session, test_settings) -> None:
    _seed_trial(db_session, registry_id="NCT90000004")
    patient_service = PatientProfileService(db_session, test_settings)
    profile = patient_service.create_profile(_profile_payload(age_years=40))

    service = _matching_service(db_session, test_settings)
    service.match(profile.id)
    service.match(profile.id)

    history = service.history(profile.id)
    assert history.total == 2
    assert all(item.summary_message for item in history.items)

    evaluation_id = history.items[0].evaluation_id
    detail = service.evaluation_detail(evaluation_id)
    assert detail is not None
    assert detail.patient_profile_id == profile.id
    assert detail.criteria


def test_evaluation_detail_unknown_id_returns_none(db_session, test_settings) -> None:
    service = _matching_service(db_session, test_settings)
    assert service.evaluation_detail("missing-id") is None


# ----------------------------------------------------------------------
# API endpoints
# ----------------------------------------------------------------------
@pytest.fixture()
def patient_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite:///:memory:",
        patient_data_api_key="test-patient-key",
        patient_allow_dev_open=False,
        admin_api_key="test-secret-admin-key",
        admin_allow_dev_open=False,
    )


@pytest.fixture()
def patient_client(
    db_session, patient_settings: Settings
) -> Generator[TestClient, None, None]:
    def _override_db() -> Generator[object, None, None]:
        yield db_session

    def _override_settings() -> Settings:
        return patient_settings

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_hybrid_search_service] = lambda: _StubHybrid(db_session)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _create_patient(client: TestClient, **overrides) -> dict:
    payload = {
        "display_label": "Synthetic Patient",
        "age_years": 30,
        "facts": [
            {
                "fact_type": "CONDITION",
                "code": "Type 2 Diabetes Mellitus",
                "display": "Type 2 Diabetes Mellitus",
                "status": "ACTIVE",
                "source": "SYNTHETIC",
                "confidence": "CERTAIN",
            }
        ],
    }
    payload.update(overrides)
    response = client.post("/api/v1/patients", json=payload, headers=PATIENT_HEADERS)
    assert response.status_code == 201, response.text
    return response.json()


def test_patient_endpoints_require_authentication(patient_client: TestClient) -> None:
    assert patient_client.post("/api/v1/patients", json={}).status_code == 401
    assert (
        patient_client.post(
            "/api/v1/patients", json={}, headers={"X-Patient-API-Key": "wrong"}
        ).status_code
        == 401
    )
    assert patient_client.get("/api/v1/patients/x").status_code == 401
    assert patient_client.get("/api/v1/matches/x").status_code == 401


def test_patient_endpoints_fail_closed_without_a_key(client: TestClient) -> None:
    # Default test settings have no patient key and APP_ENV != development.
    assert client.get("/api/v1/patients/x").status_code == 503


def test_create_and_get_patient(patient_client: TestClient) -> None:
    body = _create_patient(patient_client)
    assert body["fact_count"] == 1
    assert body["notice"]
    assert body["facts"][0]["source"] == "SYNTHETIC"

    fetched = patient_client.get(f"/api/v1/patients/{body['id']}", headers=PATIENT_HEADERS)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]
    assert fetched.json()["facts"][0]["fact_type"] == "CONDITION"


def test_get_unknown_patient_returns_404(patient_client: TestClient) -> None:
    assert (
        patient_client.get("/api/v1/patients/missing", headers=PATIENT_HEADERS).status_code
        == 404
    )


def test_patient_fact_requires_source(patient_client: TestClient) -> None:
    response = patient_client.post(
        "/api/v1/patients",
        json={"facts": [{"fact_type": "CONDITION", "code": "Asthma"}]},
        headers=PATIENT_HEADERS,
    )
    assert response.status_code == 422


def test_match_endpoint_returns_results(patient_client: TestClient, db_session) -> None:
    _seed_trial(db_session, registry_id="NCT91000001")
    body = _create_patient(patient_client)

    response = patient_client.post(
        f"/api/v1/patients/{body['id']}/match",
        json={"query": "type 2 diabetes"},
        headers=PATIENT_HEADERS,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["patient_profile_id"] == body["id"]
    assert data["total_trials_evaluated"] == 1
    assert data["notice"]
    result = data["results"][0]
    assert result["evaluation_id"]
    assert result["criteria"]
    assert "summary_message" in result


def test_match_endpoint_validates_body(patient_client: TestClient, db_session) -> None:
    body = _create_patient(patient_client)
    response = patient_client.post(
        f"/api/v1/patients/{body['id']}/match",
        json={"limit": 0},
        headers=PATIENT_HEADERS,
    )
    assert response.status_code == 422


def test_match_endpoint_unknown_patient_returns_404(patient_client: TestClient) -> None:
    response = patient_client.post(
        "/api/v1/patients/missing/match", json={}, headers=PATIENT_HEADERS
    )
    assert response.status_code == 404


def test_match_history_and_detail_endpoints(patient_client: TestClient, db_session) -> None:
    _seed_trial(db_session, registry_id="NCT91000002")
    body = _create_patient(patient_client)
    match = patient_client.post(
        f"/api/v1/patients/{body['id']}/match", json={}, headers=PATIENT_HEADERS
    ).json()
    evaluation_id = match["results"][0]["evaluation_id"]

    history = patient_client.get(
        f"/api/v1/patients/{body['id']}/matches", headers=PATIENT_HEADERS
    )
    assert history.status_code == 200
    assert history.json()["total"] == 1

    detail = patient_client.get(f"/api/v1/matches/{evaluation_id}", headers=PATIENT_HEADERS)
    assert detail.status_code == 200
    assert detail.json()["evaluation_id"] == evaluation_id

    assert (
        patient_client.get("/api/v1/matches/missing", headers=PATIENT_HEADERS).status_code
        == 404
    )


def test_trial_eligibility_criteria_endpoints(client: TestClient, db_session) -> None:
    _seed_trial(db_session, registry_id="NCT91000003")

    criteria = client.get("/api/v1/trials/NCT91000003/eligibility-criteria")
    assert criteria.status_code == 200
    payload = criteria.json()
    assert payload["inclusion_count"] == 2
    assert payload["exclusion_count"] == 1
    assert payload["notice"]
    assert all(item["original_text"] for item in payload["criteria"])

    assert client.get("/api/v1/trials/missing/eligibility-criteria").status_code == 404

    # Extraction is an administrative operation.
    assert (
        client.post("/api/v1/trials/NCT91000003/eligibility-criteria/extract").status_code == 401
    )
    extracted = client.post(
        "/api/v1/trials/NCT91000003/eligibility-criteria/extract",
        json={"use_llm": False},
        headers=ADMIN_HEADERS,
    )
    assert extracted.status_code == 200
    assert extracted.json()["total"] >= 3


def test_phase05_routes_are_registered(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in (
        "/api/v1/patients",
        "/api/v1/patients/{patient_id}",
        "/api/v1/patients/{patient_id}/match",
        "/api/v1/patients/{patient_id}/matches",
        "/api/v1/matches/{evaluation_id}",
        "/api/v1/trials/{registry_id}/eligibility-criteria",
        "/api/v1/trials/{registry_id}/eligibility-criteria/extract",
    ):
        assert path in paths
