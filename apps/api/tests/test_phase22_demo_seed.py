"""Phase 22: Verify the synthetic demonstration seed script is complete and idempotent."""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from app.models.auth import UserAccount
from app.models.institution import Institution, PatientEnquiry
from app.models.trial import Trial
from seed_demo import seed_demo_data  # type: ignore[import-not-found]


def test_seed_demo_is_idempotent_and_clearly_labelled(db_session: Session) -> None:
    first = seed_demo_data(db_session, password="TestDemoPassword#2026")
    second = seed_demo_data(db_session, password="TestDemoPassword#2026")

    assert first == second
    assert db_session.scalar(select(func.count()).select_from(UserAccount)) == 3
    assert db_session.scalar(select(func.count()).select_from(Trial)) == 1
    assert db_session.scalar(select(func.count()).select_from(Institution)) == 1
    assert db_session.scalar(select(func.count()).select_from(PatientEnquiry)) == 1

    inst = db_session.get(Institution, first["institution_id"])
    assert inst is not None
    assert "DEMO — SYNTHETIC" in inst.name
