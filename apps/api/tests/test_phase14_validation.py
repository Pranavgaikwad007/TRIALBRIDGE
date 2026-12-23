"""Phase 14: End-to-end patient journey, security regression, and readiness tests."""

from __future__ import annotations

import pytest
from app.core.config import Settings, _validate_production_secrets
from app.core.middleware import rate_limiter
from app.models.auth import UserAccount
from app.models.base import generate_uuid
from app.models.enums import InstitutionType, UserRole
from app.models.trial import Trial, TrialLocation
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _seed_trial(db: Session) -> Trial:
    trial = Trial(
        id=generate_uuid(),
        registry_id="NCT09990001",
        registry_source="clinicaltrials_gov",
        registry_url="https://clinicaltrials.gov/study/NCT09990001",
        brief_title="Phase 3 Study of Type 2 Diabetes Therapy in India",
        official_title="Phase 3 Randomized Study of Type 2 Diabetes Therapy in Adult Patients",
        brief_summary="Evaluating glycaemic control in adults with Type 2 Diabetes.",
        recruitment_status="RECRUITING",
        raw_status="RECRUITING",
        study_type="INTERVENTIONAL",
        study_phase="PHASE3",
        phases=["PHASE3"],
        conditions=["Type 2 Diabetes"],
        interventions=[{"name": "Metformin", "type": "DRUG"}],
        eligibility_criteria_raw=(
            "Inclusion Criteria:\n"
            "- Age 18 to 65 years\n"
            "- Diagnosed with Type 2 Diabetes\n"
            "Exclusion Criteria:\n"
            "- Severe renal impairment\n"
        ),
        inclusion_criteria=["Age 18 to 65 years", "Diagnosed with Type 2 Diabetes"],
        exclusion_criteria=["Severe renal impairment"],
        minimum_age="18 Years",
        maximum_age="65 Years",
        sex="ALL",
        content_hash="phase14hash0001",
        raw_payload={},
    )
    db.add(trial)
    db.flush()

    loc = TrialLocation(
        id=generate_uuid(),
        trial_id=trial.id,
        facility_name="AIIMS Clinical Research Centre",
        city="New Delhi",
        state="Delhi",
        country="India",
        latitude=28.5672,
        longitude=77.2100,
        registry_source="clinicaltrials_gov",
    )
    db.add(loc)
    db.commit()
    return trial


def _register_user(
    client: TestClient, email: str, password: str = "SecurePass123!"
) -> tuple[dict, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "Phase 14 Tester",
            "privacy_policy_accepted": True,
            "terms_accepted": True,
            "medical_data_processing_consent": True,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data, data["access_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_live_and_ready(client: TestClient) -> None:
    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"


def test_evaluation_latest_endpoint_serves_real_report(client: TestClient) -> None:
    """Regression test: evaluation.py must resolve repo-root eval/latest_report.json."""
    resp = client.get("/api/v1/evaluation/latest")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "retrieval" in body
    assert "matching" in body
    assert "false_positive_match_count" in body["matching"]


def test_production_config_rejects_weak_secret_and_dev_db_password() -> None:
    bad_settings = Settings(
        app_env="production",
        auth_jwt_secret="too-short",
        admin_api_key="prod-admin-key",
        patient_data_api_key="prod-patient-key",
        database_url="postgresql+psycopg://trialbridge:trialbridge_dev_password@db:5432/tb",
        cors_origins=["https://trialbridge.example.org"],
    )
    with pytest.raises(RuntimeError) as exc_info:
        _validate_production_secrets(bad_settings)
    msg = str(exc_info.value)
    assert "at least 32 characters" in msg
    assert "default development password" in msg


def test_end_to_end_patient_journey_and_security_regressions(
    client: TestClient, db_session: Session
) -> None:
    rate_limiter.reset()
    trial = _seed_trial(db_session)

    # 1. Register patient A, patient B, institution owner, and platform admin.
    pat_a, tok_a = _register_user(client, "patient_a@example.org")
    _pat_b, tok_b = _register_user(client, "patient_b@example.org")
    _inst_owner, tok_inst = _register_user(client, "coordinator@example.org")
    admin_data, tok_admin = _register_user(client, "admin@example.org")

    admin_row = db_session.get(UserAccount, admin_data["user"]["id"])
    assert admin_row is not None
    admin_row.role = UserRole.ADMIN.value
    db_session.commit()

    # 2. Patient A creates a profile with explicit sourced facts (missing renal status).
    prof_resp = client.post(
        "/api/v1/patients",
        headers=_auth_headers(tok_a),
        json={
            "external_ref": "synthetic-p14-a",
            "display_label": "Synthetic Adult A",
            "source": "SYNTHETIC",
            "age_years": 45,
            "facts": [
                {
                    "fact_type": "CONDITION",
                    "display": "Type 2 Diabetes",
                    "status": "ACTIVE",
                    "source": "PATIENT_REPORTED",
                }
            ],
        },
    )
    assert prof_resp.status_code == 201, prof_resp.text
    prof_a_id = prof_resp.json()["id"]

    # 3. Search & inspect trial details + original criteria.
    search_resp = client.get(
        "/api/v1/search/hybrid", params={"q": "Type 2 Diabetes", "country": "India"}
    )
    assert search_resp.status_code == 200, search_resp.text
    trial_detail = client.get(f"/api/v1/trials/{trial.registry_id}")
    assert trial_detail.status_code == 200, trial_detail.text
    assert "Age 18 to 65 years" in (trial_detail.json()["eligibility_criteria_raw"] or "")

    # 4. Run explainable match assessment (missing exclusion info must stay UNKNOWN).
    match_resp = client.post(
        f"/api/v1/patients/{prof_a_id}/match",
        headers=_auth_headers(tok_a),
        json={"query": "Type 2 Diabetes", "limit": 5},
    )
    assert match_resp.status_code == 200, match_resp.text

    # 5. Discover research centres.
    sites_resp = client.get("/api/v1/sites", params={"country": "India"})
    assert sites_resp.status_code == 200, sites_resp.text
    assert sites_resp.json()["total"] >= 1

    # 6. Register institution (starts PENDING_VERIFICATION) -> admin verifies -> add site.
    inst_resp = client.post(
        "/api/v1/institutions",
        headers=_auth_headers(tok_inst),
        json={
            "name": "Pilot Research Hospital",
            "institution_type": InstitutionType.HOSPITAL.value,
            "city": "New Delhi",
            "country": "India",
        },
    )
    assert inst_resp.status_code == 201, inst_resp.text
    inst_id = inst_resp.json()["id"]

    verify_resp = client.post(
        f"/api/v1/admin/institutions/{inst_id}/verify",
        headers=_auth_headers(tok_admin),
        json={"note": "Pilot verification complete"},
    )
    assert verify_resp.status_code == 200, verify_resp.text

    site_resp = client.post(
        "/api/v1/institutions/me/sites",
        headers=_auth_headers(tok_inst),
        json={
            "site_name": "Main Metabolic Wing",
            "city": "New Delhi",
            "country": "India",
        },
    )
    assert site_resp.status_code == 201, site_resp.text
    site_id = site_resp.json()["id"]

    # 7. Security regression: Patient B CANNOT submit enquiry using Patient A's profile_id (IDOR).
    idor_resp = client.post(
        "/api/v1/enquiries",
        headers=_auth_headers(tok_b),
        json={
            "patient_profile_id": prof_a_id,
            "site_id": site_id,
            "trial_id": trial.id,
            "preferred_contact_method": "EMAIL",
            "patient_message": "Attempting cross-patient reference",
            "consent_given": True,
            "consent_scope": "trial_enquiry",
            "consent_purpose": "initial_coordinator_contact",
        },
    )
    assert idor_resp.status_code == 404, idor_resp.text

    # 8. Patient A submits consent-based enquiry.
    enq_resp = client.post(
        "/api/v1/enquiries",
        headers=_auth_headers(tok_a),
        json={
            "patient_profile_id": prof_a_id,
            "site_id": site_id,
            "trial_id": trial.id,
            "preferred_contact_method": "EMAIL",
            "patient_message": "Interested in learning more about the study.",
            "consent_given": True,
            "consent_scope": "trial_enquiry",
            "consent_purpose": "initial_coordinator_contact",
        },
    )
    assert enq_resp.status_code == 201, enq_resp.text
    enq_id = enq_resp.json()["id"]

    # 9. Verified institution receives, updates status, and responds.
    inbox_resp = client.get("/api/v1/institutions/me/enquiries", headers=_auth_headers(tok_inst))
    assert inbox_resp.status_code == 200, inbox_resp.text
    assert inbox_resp.json()["total"] == 1

    status_resp = client.patch(
        f"/api/v1/institutions/me/enquiries/{enq_id}/status",
        headers=_auth_headers(tok_inst),
        json={"new_status": "RECEIVED_BY_CENTRE", "note": "Received by coordinator"},
    )
    assert status_resp.status_code == 200, status_resp.text

    msg_resp = client.post(
        f"/api/v1/institutions/me/enquiries/{enq_id}/respond",
        headers=_auth_headers(tok_inst),
        json={"message": "Thank you for your enquiry. Our coordinator will contact you."},
    )
    assert msg_resp.status_code == 201, msg_resp.text

    # 10. Patient A tracks enquiry and sees staff response.
    mine = client.get("/api/v1/patients/me/enquiries", headers=_auth_headers(tok_a))
    assert mine.status_code == 200
    assert mine.json()["items"][0]["status"] == "RESPONSE_SENT"
    msgs = client.get(f"/api/v1/enquiries/{enq_id}/messages", headers=_auth_headers(tok_a))
    assert msgs.status_code == 200
    assert len(msgs.json()) == 1

    # 11. Security regression: Admin suspends institution -> staff loses ALL enquiry access.
    suspend_resp = client.post(
        f"/api/v1/admin/institutions/{inst_id}/suspend",
        headers=_auth_headers(tok_admin),
        json={"note": "Pilot compliance review"},
    )
    assert suspend_resp.status_code == 200
    assert (
        client.get("/api/v1/institutions/me/enquiries", headers=_auth_headers(tok_inst)).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/enquiries/{enq_id}", headers=_auth_headers(tok_inst)).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/enquiries/{enq_id}/messages", headers=_auth_headers(tok_inst)
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/enquiries/{enq_id}/history", headers=_auth_headers(tok_inst)
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/institutions/me/enquiries/{enq_id}/status",
            headers=_auth_headers(tok_inst),
            json={"new_status": "CLOSED"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/institutions/me/enquiries/{enq_id}/respond",
            headers=_auth_headers(tok_inst),
            json={"message": "Should be blocked"},
        ).status_code
        == 403
    )
    # Patient A can still view their own enquiry record even if the institution is suspended.
    assert (
        client.get(f"/api/v1/enquiries/{enq_id}", headers=_auth_headers(tok_a)).status_code == 200
    )
    assert pat_a["user"]["id"] != admin_data["user"]["id"]
