"""Comprehensive security, authentication, RBAC, ownership, consent & audit tests."""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.auth_crypto import (
    decrypt_sensitive_field,
    encrypt_sensitive_field,
    hash_password,
    redact_sensitive_mapping,
    verify_password,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.middleware import CSRF_COOKIE_NAME, CSRF_HEADER_NAME, rate_limiter
from app.main import create_app
from app.models.auth import UserAccount
from app.models.base import Base
from app.models.enums import UserRole


@pytest.fixture()
def security_client():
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
        auth_jwt_secret="test-jwt-secret-key-please-use-a-long-random-value",
        auth_expose_dev_tokens=True,
        auth_max_failed_logins=3,
        auth_rate_limit_requests=25,
        auth_rate_limit_window_seconds=60,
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

    def override_settings():
        return settings

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = override_settings

    with TestClient(app) as client:
        yield client, TestingSession

    app.dependency_overrides.clear()
    engine.dispose()


def _register(client: TestClient, email: str, password: str = "StrongPass123!"):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "Synthetic User",
            "privacy_policy_accepted": True,
            "terms_accepted": True,
            "medical_data_processing_consent": True,
        },
    )


def test_password_hashing_uses_argon2id():
    hashed = hash_password("StrongPass123!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_field_encryption_roundtrip_and_redaction():
    key = Fernet.generate_key().decode("utf-8")
    token = encrypt_sensitive_field("sensitive-note", key)
    assert token != "sensitive-note"
    assert decrypt_sensitive_field(token, key) == "sensitive-note"

    redacted = redact_sensitive_mapping(
        {"email": "a@example.com", "password": "secret", "nested": {"access_token": "jwt"}}
    )
    assert redacted["password"] == "[REDACTED]"
    assert redacted["nested"]["access_token"] == "[REDACTED]"
    assert redacted["email"] == "a@example.com"


def test_registration_validation_and_duplicate_rejection(security_client):
    client, _ = security_client
    weak = client.post(
        "/api/v1/auth/register",
        json={"email": "u1@example.com", "password": "short"},
    )
    assert weak.status_code == 422

    ok = _register(client, "u1@example.com")
    assert ok.status_code == 201
    assert ok.json()["user"]["role"] == "PATIENT"

    dup = _register(client, "U1@example.com")
    assert dup.status_code == 409


def test_login_lockout_and_logout(security_client):
    client, _ = security_client
    reg = _register(client, "lock@example.com")
    assert reg.status_code == 201

    for _ in range(3):
        bad = client.post(
            "/api/v1/auth/login",
            json={"email": "lock@example.com", "password": "WrongPassword99"},
        )
        assert bad.status_code == 401

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@example.com", "password": "StrongPass123!"},
    )
    assert locked.status_code == 429

    # Logout using the registration session token.
    token = reg.json()["access_token"]
    out = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert out.status_code == 204
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == 401
    )


def test_refresh_token_rotation_and_reuse_detection(security_client):
    client, _ = security_client
    reg = _register(client, "rot@example.com")
    assert reg.status_code == 201
    old_refresh = client.cookies.get("tb_refresh")
    csrf = client.cookies.get(CSRF_COOKIE_NAME)
    assert old_refresh and csrf

    rotated = client.post("/api/v1/auth/refresh", headers={CSRF_HEADER_NAME: csrf})
    assert rotated.status_code == 200
    new_refresh = client.cookies.get("tb_refresh")
    assert new_refresh and new_refresh != old_refresh

    # Replay the old rotated refresh token with the current CSRF token — must fail and revoke family.
    new_csrf = client.cookies.get(CSRF_COOKIE_NAME)
    client.cookies.set("tb_refresh", old_refresh)
    replayed = client.post("/api/v1/auth/refresh", headers={CSRF_HEADER_NAME: new_csrf})
    assert replayed.status_code == 401


def test_password_reset_does_not_reveal_email_existence(security_client):
    client, _ = security_client
    _register(client, "reset@example.com")

    unknown = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "missing@example.com"},
    )
    known = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "reset@example.com"},
    )
    assert unknown.status_code == 200
    assert known.status_code == 200
    assert unknown.json()["message"] == known.json()["message"]

    token = known.json()["reset_token_preview"]
    assert token
    confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "new_password": "NewStrongPassword456"},
    )
    assert confirm.status_code == 204

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "NewStrongPassword456"},
    )
    assert login.status_code == 200


def test_csrf_protection_enforced_for_cookie_mutations(security_client):
    client, _ = security_client
    _register(client, "csrf@example.com")
    # Missing X-CSRF-Token header while using cookie session must be blocked (403).
    blocked = client.post(
        "/api/v1/consent",
        json={"purpose": "RESEARCH_SHARING", "granted": True},
    )
    assert blocked.status_code == 403

    csrf = client.cookies.get(CSRF_COOKIE_NAME)
    allowed = client.post(
        "/api/v1/consent",
        json={"purpose": "RESEARCH_SHARING", "granted": True},
        headers={CSRF_HEADER_NAME: csrf},
    )
    assert allowed.status_code == 201


def test_cross_account_idor_and_rbac_enforcement(security_client):
    client, SessionLocal = security_client
    alice = _register(client, "alice@example.com").json()
    bob = _register(client, "bob@example.com").json()

    alice_hdr = {"Authorization": f"Bearer {alice['access_token']}"}
    bob_hdr = {"Authorization": f"Bearer {bob['access_token']}"}

    # Alice creates a patient profile.
    created = client.post(
        "/api/v1/patients",
        json={"age_years": 45, "country": "India", "facts": []},
        headers=alice_hdr,
    )
    assert created.status_code == 201
    profile_id = created.json()["id"]

    # Bob MUST NOT read Alice's profile (IDOR blocked).
    assert client.get(f"/api/v1/patients/{profile_id}", headers=bob_hdr).status_code == 403
    # Alice CAN read her own profile.
    assert client.get(f"/api/v1/patients/{profile_id}", headers=alice_hdr).status_code == 200

    # Patient MUST NOT read admin audit log (privilege escalation blocked).
    assert client.get("/api/v1/auth/admin/audit-events", headers=alice_hdr).status_code == 403

    # Promote Bob to ADMIN via DB and verify he can read audit logs.
    with SessionLocal() as db:
        user = db.get(UserAccount, bob["user"]["id"])
        user.role = UserRole.ADMIN.value
        db.commit()

    audit_resp = client.get("/api/v1/auth/admin/audit-events", headers=bob_hdr)
    assert audit_resp.status_code == 200
    events = audit_resp.json()
    assert len(events) >= 1
    assert any(ev["action"] == "patient.profile_read" and ev["outcome"] == "DENIED" for ev in events)


def test_researcher_access_requires_grant_and_consent(security_client):
    client, SessionLocal = security_client
    patient = _register(client, "pat@example.com").json()
    researcher = _register(client, "res@example.com").json()
    admin = _register(client, "adm@example.com").json()

    with SessionLocal() as db:
        db.get(UserAccount, researcher["user"]["id"]).role = UserRole.CLINICAL_RESEARCHER.value
        db.get(UserAccount, admin["user"]["id"]).role = UserRole.ADMIN.value
        db.commit()

    pat_hdr = {"Authorization": f"Bearer {patient['access_token']}"}
    res_hdr = {"Authorization": f"Bearer {researcher['access_token']}"}
    adm_hdr = {"Authorization": f"Bearer {admin['access_token']}"}

    profile_id = client.post(
        "/api/v1/patients",
        json={"age_years": 50, "facts": []},
        headers=pat_hdr,
    ).json()["id"]

    # Without grant or consent -> denied.
    assert client.get(f"/api/v1/patients/{profile_id}", headers=res_hdr).status_code == 403

    # Admin creates grant, but patient has NOT granted RESEARCH_SHARING yet -> still denied.
    grant = client.post(
        "/api/v1/auth/admin/researcher-grants",
        json={
            "researcher_user_id": researcher["user"]["id"],
            "patient_profile_id": profile_id,
            "purpose": "Approved screening protocol",
        },
        headers=adm_hdr,
    )
    assert grant.status_code == 201
    assert client.get(f"/api/v1/patients/{profile_id}", headers=res_hdr).status_code == 403

    # Patient grants RESEARCH_SHARING -> allowed.
    client.post(
        "/api/v1/consent",
        json={"purpose": "RESEARCH_SHARING", "granted": True},
        headers=pat_hdr,
    )
    assert client.get(f"/api/v1/patients/{profile_id}", headers=res_hdr).status_code == 200

    # Patient withdraws RESEARCH_SHARING -> immediately denied again & grant revoked.
    client.post(
        "/api/v1/consent",
        json={"purpose": "RESEARCH_SHARING", "granted": False},
        headers=pat_hdr,
    )
    assert client.get(f"/api/v1/patients/{profile_id}", headers=res_hdr).status_code == 403


def test_security_headers_present(security_client):
    client, _ = security_client
    resp = client.get("/health")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert resp.headers.get("Cache-Control") == "no-store"


def test_auth_rate_limiting_triggers_429(security_client):
    client, _ = security_client
    rate_limiter.reset()
    statuses = []
    for _ in range(35):
        r = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "nobody@example.com"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses
