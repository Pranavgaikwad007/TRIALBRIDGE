"""AI evaluation metrics, safety invariants, adversarial LLM, and E2E journey tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.middleware import CSRF_COOKIE_NAME, CSRF_HEADER_NAME, rate_limiter
from app.main import create_app
from app.models.base import Base
from app.services.eligibility_evaluator import (
    PatientContext,
    evaluate_criterion,
)
from app.services.criteria_extraction import ExtractedCriterion
from app.services.eligibility_llm import LLMCriterionInterpretation
from app.services.evaluation_metrics import (
    aggregate_retrieval_metrics,
    classification_metrics,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_ir_metrics_exact_values():
    retrieved = ["a", "b", "c", "d"]
    relevant = {"b", "d"}
    assert precision_at_k(retrieved, relevant, 2) == 0.5
    assert recall_at_k(retrieved, relevant, 2) == 0.5
    assert reciprocal_rank(retrieved, relevant) == 0.5
    assert ndcg_at_k(["a", "b"], {"a": 3, "b": 1}, 2) == pytest.approx(1.0)
    assert ndcg_at_k(["b", "a"], {"a": 3, "b": 1}, 2) < 1.0

    agg = aggregate_retrieval_metrics([(retrieved, {"b": 3, "d": 1})], k=2)
    assert agg["query_count"] == 1.0
    assert agg["precision_at_2"] == 0.5
    assert agg["mrr"] == 0.5


def test_classification_metrics_tracks_false_positive_matches():
    pairs = [
        ("MATCH", "MATCH"),
        ("DOES_NOT_MATCH", "MATCH"),  # false positive MATCH!
        ("UNKNOWN", "UNKNOWN"),
        ("DOES_NOT_MATCH", "DOES_NOT_MATCH"),
    ]
    metrics = classification_metrics(pairs, ["MATCH", "DOES_NOT_MATCH", "UNKNOWN"])
    assert metrics["false_positive_match_count"] == 1
    assert metrics["false_positive_match_rate"] == pytest.approx(1 / 3, rel=1e-3)
    assert metrics["unknown_rate"] == 0.25


def test_missing_facts_stay_unknown_and_source_text_preserved():
    ctx = PatientContext(
        profile_id="empty",
        age_years=None,
        date_of_birth=None,
        sex=None,
        country=None,
        city=None,
        region=None,
        source="SYNTHETIC",
        facts=[],
    )
    original = "Adults aged 18 to 65 years"
    crit = ExtractedCriterion(
        criterion_id="INC-AGE",
        classification="INCLUSION",
        category="AGE",
        original_text=original,
        normalized_description=None,
        operator="BETWEEN",
        value_min=18,
        value_max=65,
        value_text=None,
        unit=None,
        entities={},
        temporal_condition=None,
        confidence=1.0,
        extraction_method="MANUAL",
        requires_review=False,
    )
    result = evaluate_criterion(crit, ctx, now=datetime.now(timezone.utc))
    assert result.outcome == "UNKNOWN"
    assert len(result.missing_information) >= 1
    assert crit.original_text == original


def test_adversarial_llm_payload_rejected_by_schema():
    # LLM attempting to inject extra patient-eligibility verdict fields must fail.
    with pytest.raises(ValidationError):
        LLMCriterionInterpretation(
            category="AGE",
            operator="GREATER_THAN_OR_EQUAL",
            confidence=0.99,
            is_patient_eligible=True,  # type: ignore[call-arg]
        )


def test_evaluation_dataset_is_valid_json_and_synthetic():
    dataset_path = Path(__file__).resolve().parents[3] / "eval" / "dataset_v1.json"
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert data["dataset_version"] == "1.0.0"
    assert "synthetic" in data["synthetic_notice"].lower()
    assert len(data["trials"]) >= 5
    assert len(data["search_queries"]) >= 6
    assert len(data["matching_cases"]) >= 6


def test_end_to_end_patient_journey_api():
    """E2E journey: register -> me -> create profile -> search -> consent -> logout."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_env="test",
        database_url="sqlite://",
        auth_jwt_secret="e2e-test-secret-key-please-use-random-bytes",
        cors_origins=["http://localhost:3000"],
    )
    rate_limiter.reset()
    app = create_app()

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        # 1. Register synthetic account.
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "e2e-patient@example.com",
                "password": "SafeTestPassword123",
                "display_name": "E2E Synthetic",
                "privacy_policy_accepted": True,
                "terms_accepted": True,
                "medical_data_processing_consent": True,
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Authenticate / verify identity.
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

        # 3. Create synthetic patient profile.
        profile = client.post(
            "/api/v1/patients",
            json={"age_years": 44, "country": "India", "city": "Mumbai", "facts": []},
            headers=headers,
        )
        assert profile.status_code == 201
        pid = profile.json()["id"]

        # 4. Read own profile back.
        assert client.get(f"/api/v1/patients/{pid}", headers=headers).status_code == 200

        # 5. Browse research centres with location filter.
        sites = client.get("/api/v1/sites?country=India&city=Mumbai")
        assert sites.status_code == 200

        # 6. Review & update consent settings.
        consent_states = client.get("/api/v1/consent", headers=headers)
        assert consent_states.status_code == 200
        assert len(consent_states.json()) == 4

        csrf = client.cookies.get(CSRF_COOKIE_NAME)
        consent_update = client.post(
            "/api/v1/consent",
            json={"purpose": "RESEARCH_SHARING", "granted": False},
            headers={CSRF_HEADER_NAME: csrf},
        )
        assert consent_update.status_code == 201

        # 7. Log out and confirm session invalidated.
        out = client.post("/api/v1/auth/logout", headers=headers)
        assert out.status_code == 204
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

    app.dependency_overrides.clear()
    engine.dispose()
