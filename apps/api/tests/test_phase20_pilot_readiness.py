"""Phase 20: Pilot feedback lifecycle, RBAC, and explicit pilot readiness tests."""

from __future__ import annotations

from app.api.v1.pilot_feedback import feedback_store
from app.models.auth import UserAccount
from app.models.enums import UserRole
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_pilot_feedback_and_readiness_workflow(client: TestClient, db_session: Session) -> None:
    feedback_store.reset()

    # Unauthenticated blocked.
    assert (
        client.post(
            "/api/v1/pilot/feedback",
            json={"category": "search_relevance", "summary": "Good search results."},
        ).status_code
        == 401
    )
    assert client.get("/api/v1/admin/operations/pilot-readiness").status_code == 401

    # Register user -> can submit feedback, CANNOT access admin review/readiness.
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "p20_user@example.org",
            "password": "Password123!",
            "display_name": "P20 User",
            "privacy_policy_accepted": True,
            "terms_accepted": True,
            "medical_data_processing_consent": True,
        },
    )
    assert r.status_code == 201
    tok = r.json()["access_token"]
    hdrs = {"Authorization": f"Bearer {tok}"}

    created = client.post(
        "/api/v1/pilot/feedback",
        headers=hdrs,
        json={
            "category": "matching_clarity",
            "summary": "UNKNOWN explanation is clear and conservative.",
            "severity": "LOW",
        },
    )
    assert created.status_code == 201
    fb_id = created.json()["id"]
    assert client.get("/api/v1/admin/operations/feedback", headers=hdrs).status_code == 403
    assert client.get("/api/v1/admin/operations/pilot-readiness", headers=hdrs).status_code == 403

    # Promote to ADMIN -> review feedback + inspect explicit readiness states.
    acct = db_session.get(UserAccount, r.json()["user"]["id"])
    assert acct is not None
    acct.role = UserRole.ADMIN.value
    db_session.commit()

    items = client.get("/api/v1/admin/operations/feedback", headers=hdrs).json()
    assert len(items) == 1
    updated = client.patch(
        f"/api/v1/admin/operations/feedback/{fb_id}",
        headers=hdrs,
        json={"status": "RESOLVED", "resolution_notes": "Acknowledged for pilot."},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "RESOLVED"

    readiness = client.get("/api/v1/admin/operations/pilot-readiness", headers=hdrs)
    assert readiness.status_code == 200
    body = readiness.json()
    assert body["overall_pilot_decision"] == "GO_SYNTHETIC_DATA_PILOT_ONLY"
    for state in body["states"].values():
        assert state in {"READY", "NEEDS_ATTENTION", "BLOCKED", "NOT_VERIFIED"}
