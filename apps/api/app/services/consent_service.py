"""Consent management service with independent purposes and withdrawal tracking."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import ConsentRecord
from app.models.enums import ConsentPurpose
from app.schemas.auth import ConsentStateSummary

CONSENT_METADATA: dict[ConsentPurpose, dict[str, str]] = {
    ConsentPurpose.PRIVACY_POLICY: {
        "explanation": (
            "Confirms you have read how TrialBridge collects, protects, retains, and "
            "deletes personal account information."
        ),
        "withdrawal_effect": (
            "Withdrawing privacy-policy acknowledgement restricts new account processing "
            "until re-accepted or the account is closed."
        ),
    },
    ConsentPurpose.TERMS_OF_SERVICE: {
        "explanation": (
            "Confirms you understand TrialBridge is an informational discovery tool, not "
            "a medical diagnosis or eligibility authority."
        ),
        "withdrawal_effect": (
            "Withdrawing terms acceptance disables interactive matching features until "
            "re-accepted."
        ),
    },
    ConsentPurpose.MEDICAL_DATA_PROCESSING: {
        "explanation": (
            "Allows TrialBridge to compare your structured profile facts against published "
            "clinical trial eligibility criteria."
        ),
        "withdrawal_effect": (
            "Withdrawing stops all new eligibility evaluations and revokes active "
            "researcher-sharing grants linked to this account."
        ),
    },
    ConsentPurpose.RESEARCH_SHARING: {
        "explanation": (
            "Optional consent allowing explicitly authorized clinical researchers to view "
            "your matching profile when you grant access."
        ),
        "withdrawal_effect": (
            "Withdrawing immediately revokes any active researcher access to your profile."
        ),
    },
}


class ConsentService:
    """Append-only consent history and current effective state per purpose."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def record(
        self,
        *,
        user_id: str,
        purpose: ConsentPurpose,
        granted: bool,
        version: str,
    ) -> ConsentRecord:
        meta = CONSENT_METADATA[purpose]
        entry = ConsentRecord(
            user_id=user_id,
            purpose=purpose.value,
            version=version,
            granted=granted,
            explanation=meta["explanation"],
        )
        self._db.add(entry)
        self._db.commit()
        self._db.refresh(entry)
        return entry

    def history(self, user_id: str) -> list[ConsentRecord]:
        stmt = (
            select(ConsentRecord)
            .where(ConsentRecord.user_id == user_id)
            .order_by(ConsentRecord.recorded_at.desc())
        )
        return list(self._db.scalars(stmt).all())

    def current_states(self, user_id: str) -> list[ConsentStateSummary]:
        records = self.history(user_id)
        latest: dict[str, ConsentRecord] = {}
        for row in records:
            if row.purpose not in latest:
                latest[row.purpose] = row

        summaries: list[ConsentStateSummary] = []
        for purpose in ConsentPurpose:
            meta = CONSENT_METADATA[purpose]
            row = latest.get(purpose.value)
            summaries.append(
                ConsentStateSummary(
                    purpose=purpose,
                    granted=bool(row.granted) if row else False,
                    version=row.version if row else None,
                    recorded_at=row.recorded_at if row else None,
                    explanation=meta["explanation"],
                    withdrawal_effect=meta["withdrawal_effect"],
                )
            )
        return summaries

    def has_active_consent(self, user_id: str, purpose: ConsentPurpose) -> bool:
        stmt = (
            select(ConsentRecord)
            .where(
                ConsentRecord.user_id == user_id,
                ConsentRecord.purpose == purpose.value,
            )
            .order_by(ConsentRecord.recorded_at.desc())
            .limit(1)
        )
        row = self._db.scalars(stmt).first()
        return bool(row and row.granted)
