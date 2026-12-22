"""Cryptographic, password-policy, JWT, and sensitive-data redaction helpers.

Design guarantees:
- Password hashing uses Argon2id (via ``argon2-cffi``). Plain-text passwords are
  never stored or logged.
- Refresh tokens, password reset tokens, and email verification tokens are
  generated with ``secrets.token_urlsafe`` and stored exclusively as SHA-256
  hex digests.
- Access tokens are short-lived signed JWTs (HS256) carrying only minimal claims
  (``sub``, ``role``, ``sid``, ``jti``, ``iat``, ``exp``, ``type``).
- Optional field-level encryption uses Fernet (AES-128-CBC + HMAC-SHA256) with
  an environment-supplied key; never hardcoded.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)

# Minimum password requirements (NIST-aligned length + basic diversity).
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

_COMMON_WEAK_PASSWORDS = frozenset(
    {
        "password123",
        "password1234",
        "qwerty12345",
        "1234567890",
        "123456789012",
        "letmein1234",
        "welcome1234",
        "trialbridge1",
    }
)

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|passwd|secret|token|authorization|cookie|api[_-]?key|reset[_-]?link|csrf)",
    re.IGNORECASE,
)


class PasswordPolicyError(ValueError):
    """Raised when a supplied password does not satisfy policy rules."""


def validate_password_policy(password: str, *, email: str | None = None) -> None:
    """Validate password strength before hashing."""
    if not isinstance(password, str):
        raise PasswordPolicyError("Password must be a string.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at most {MAX_PASSWORD_LENGTH} characters long."
        )
    lower = password.lower()
    if lower in _COMMON_WEAK_PASSWORDS:
        raise PasswordPolicyError("Password is too common. Please choose a stronger password.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise PasswordPolicyError("Password must include both letters and numbers.")
    if email:
        local_part = email.split("@", 1)[0].strip().lower()
        if len(local_part) >= 4 and local_part in lower:
            raise PasswordPolicyError("Password must not contain your email name.")


def hash_password(password: str) -> str:
    """Hash a password with Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2id hash in constant time."""
    if not password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Return True if the hash parameters should be upgraded."""
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically strong URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of an opaque token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    subject: str,
    role: str,
    session_id: str,
    secret_key: str,
    expires_minutes: int = 15,
    issuer: str = "trialbridge",
) -> str:
    """Mint a short-lived signed JWT access token."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "sid": session_id,
        "type": "access",
        "iss": issuer,
        "jti": secrets.token_hex(12),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, secret_key, algorithm="HS256")


def decode_access_token(
    token: str,
    *,
    secret_key: str,
    issuer: str = "trialbridge",
) -> dict[str, Any]:
    """Decode and validate an access token, raising ``jwt.PyJWTError`` on failure."""
    payload = jwt.decode(
        token,
        secret_key,
        algorithms=["HS256"],
        issuer=issuer,
        options={"require": ["sub", "role", "sid", "type", "exp", "iat"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type.")
    return payload


def normalize_email(email: str) -> str:
    """Canonical lowercase trimmed email address."""
    return email.strip().lower()


def summarize_user_agent(user_agent: str | None) -> str | None:
    """Keep a short, privacy-safe summary of the User-Agent header."""
    if not user_agent:
        return None
    cleaned = " ".join(user_agent.strip().split())
    return cleaned[:160] if cleaned else None


def encrypt_sensitive_field(plaintext: str, encryption_key: str | None) -> str:
    """Encrypt a sensitive string using Fernet if a key is configured."""
    if not encryption_key:
        raise RuntimeError("FIELD_ENCRYPTION_KEY is not configured.")
    fernet = Fernet(encryption_key.encode("utf-8"))
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_sensitive_field(ciphertext: str, encryption_key: str | None) -> str:
    """Decrypt a Fernet-encrypted sensitive string."""
    if not encryption_key:
        raise RuntimeError("FIELD_ENCRYPTION_KEY is not configured.")
    try:
        fernet = Fernet(encryption_key.encode("utf-8"))
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt sensitive field.") from exc


def redact_sensitive_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively redact sensitive keys from dictionaries before logging/auditing."""
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        if _SENSITIVE_KEY_PATTERN.search(str(key)):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = redact_sensitive_mapping(value)
        elif isinstance(value, list):
            sanitized[key] = [
                redact_sensitive_mapping(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = value
    return sanitized
