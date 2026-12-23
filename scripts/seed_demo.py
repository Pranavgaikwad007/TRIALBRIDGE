"""Phase 22: Reproducible, idempotent synthetic stakeholder demo seeder.

SAFETY RULES:
- Uses ONLY clearly labelled synthetic accounts, profiles, and demo institutions.
- NEVER represents a fictional institution as a real clinical partner.
- NEVER fabricates clinical trial results or real patient medical records.
- Passwords must be provided via ``DEMO_USER_PASSWORD`` in staging environments.

Usage:
    python scripts/seed_demo.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.core.auth_crypto import hash_password
from app.core.database import get_session_factory
from app.models.auth import UserAccount
from app.models.base import generate_uuid, utc_now
from app.models.eligibility import PatientMedicalFact, PatientProfile
from app.models.enums import (
    EnquiryStatus,
    FactSource,
    FactStatus,
    InstitutionMembershipStatus,
    InstitutionStaffRole,
    InstitutionType,
    InstitutionVerificationStatus,
    PatientFactType,
    SiteAvailabilityStatus,
    UserRole,
)
from app.models.institution import (
    EnquiryMessage,
    Institution,
    InstitutionMembership,
    InstitutionSite,
    PatientEnquiry,
)
from app.models.trial import Trial, TrialLocation
from sqlalchemy import select
from sqlalchemy.orm import Session

DEMO_PATIENT_EMAIL = "demo.patient@synthetic.trialbridge.local"
DEMO_COORDINATOR_EMAIL = "demo.coordinator@synthetic.trialbridge.local"
DEMO_ADMIN_EMAIL = "demo.admin@synthetic.trialbridge.local"
DEMO_TRIAL_REGISTRY_ID = "NCT00000000-DEMO"


def _get_or_create_user(
    db: Session, *, email: str, display_name: str, role: UserRole, password: str
) -> UserAccount:
    existing = db.scalars(
        select(UserAccount).where(UserAccount.email_normalized == email.lower())
    ).first()
    if existing is not None:
        return existing
    user = UserAccount(
        id=generate_uuid(),
        email=email,
        email_normalized=email.lower(),
        display_name=display_name,
        password_hash=hash_password(password),
        role=role.value,
        is_active=True,
        email_verified=True,
        password_changed_at=utc_now(),
    )
    db.add(user)
    db.flush()
    return user


def seed_demo_data(db: Session, *, password: str | None = None) -> dict[str, Any]:
    """Seed a complete, clearly labelled synthetic demonstration journey (idempotent)."""
    demo_pw = password or os.environ.get("DEMO_USER_PASSWORD") or "DemoSynthetic#2026"

    patient_user = _get_or_create_user(
        db,
        email=DEMO_PATIENT_EMAIL,
        display_name="[DEMO — SYNTHETIC] Patient",
        role=UserRole.PATIENT,
        password=demo_pw,
    )
    coord_user = _get_or_create_user(
        db,
        email=DEMO_COORDINATOR_EMAIL,
        display_name="[DEMO — SYNTHETIC] Coordinator",
        role=UserRole.CLINICAL_RESEARCHER,
        password=demo_pw,
    )
    admin_user = _get_or_create_user(
        db,
        email=DEMO_ADMIN_EMAIL,
        display_name="[DEMO — SYNTHETIC] Admin",
        role=UserRole.ADMIN,
        password=demo_pw,
    )

    trial = db.scalars(
        select(Trial).where(
            Trial.registry_source == "clinicaltrials_gov",
            Trial.registry_id == DEMO_TRIAL_REGISTRY_ID,
        )
    ).first()
    if trial is None:
        trial = Trial(
            id=generate_uuid(),
            registry_source="clinicaltrials_gov",
            registry_id=DEMO_TRIAL_REGISTRY_ID,
            registry_url="https://clinicaltrials.gov/",
            brief_title="[DEMO — SYNTHETIC] Type 2 Diabetes Discovery Example",
            official_title=(
                "[DEMO — SYNTHETIC] Illustrative Study Record for Stakeholder Walkthrough Only"
            ),
            brief_summary=(
                "Synthetic demonstration record illustrating search, criteria review, "
                "and consent-based enquiry workflows. Not a real recruiting clinical trial."
            ),
            recruitment_status="RECRUITING",
            raw_status="DEMO_SYNTHETIC",
            study_type="INTERVENTIONAL",
            study_phase="PHASE3",
            phases=["PHASE3"],
            conditions=["Type 2 Diabetes"],
            interventions=[{"name": "Metformin (illustrative)", "type": "DRUG"}],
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
            content_hash="demo-synthetic-phase22",
            raw_payload={"synthetic_demo": True},
        )
        db.add(trial)
        db.flush()
        db.add(
            TrialLocation(
                id=generate_uuid(),
                trial_id=trial.id,
                facility_name="[DEMO — SYNTHETIC] Demonstration Research Centre",
                city="New Delhi",
                state="Delhi",
                country="India",
                latitude=28.6139,
                longitude=77.2090,
                registry_source="clinicaltrials_gov",
            )
        )

    profile = db.scalars(
        select(PatientProfile).where(
            PatientProfile.owner_user_id == patient_user.id,
            PatientProfile.external_ref == "demo-synthetic-profile-1",
        )
    ).first()
    if profile is None:
        profile = PatientProfile(
            id=generate_uuid(),
            owner_user_id=patient_user.id,
            external_ref="demo-synthetic-profile-1",
            display_label="[DEMO — SYNTHETIC] Adult Profile",
            age_years=45,
            country="India",
            city="New Delhi",
            source=FactSource.SYNTHETIC.value,
        )
        db.add(profile)
        db.flush()
        db.add(
            PatientMedicalFact(
                id=generate_uuid(),
                patient_profile_id=profile.id,
                fact_type=PatientFactType.CONDITION.value,
                display="Type 2 Diabetes",
                status=FactStatus.ACTIVE.value,
                source=FactSource.SYNTHETIC.value,
                fact_hash="demo-synthetic-t2dm-hash",
            )
        )

    inst = db.scalars(
        select(Institution).where(Institution.owner_user_id == coord_user.id)
    ).first()
    if inst is None:
        inst = Institution(
            id=generate_uuid(),
            owner_user_id=coord_user.id,
            name="[DEMO — SYNTHETIC] Fictional Research Hospital",
            institution_type=InstitutionType.HOSPITAL.value,
            city="New Delhi",
            country="India",
            verification_status=InstitutionVerificationStatus.VERIFIED.value,
            verified_by_user_id=admin_user.id,
            verified_at=utc_now(),
            verification_note="Synthetic demo record — NOT a real partner.",
        )
        db.add(inst)
        db.flush()
        db.add(
            InstitutionMembership(
                id=generate_uuid(),
                institution_id=inst.id,
                user_id=coord_user.id,
                role=InstitutionStaffRole.INSTITUTION_ADMIN.value,
                status=InstitutionMembershipStatus.ACTIVE.value,
            )
        )

    site = db.scalars(
        select(InstitutionSite).where(InstitutionSite.institution_id == inst.id)
    ).first()
    if site is None:
        site = InstitutionSite(
            id=generate_uuid(),
            institution_id=inst.id,
            trial_id=trial.id,
            site_name="[DEMO — SYNTHETIC] Metabolic Study Wing",
            availability_status=SiteAvailabilityStatus.UNVERIFIED.value,
        )
        db.add(site)
        db.flush()

    enquiry = db.scalars(
        select(PatientEnquiry).where(
            PatientEnquiry.patient_user_id == patient_user.id,
            PatientEnquiry.site_id == site.id,
        )
    ).first()
    if enquiry is None:
        now = utc_now()
        enquiry = PatientEnquiry(
            id=generate_uuid(),
            patient_profile_id=profile.id,
            patient_user_id=patient_user.id,
            institution_id=inst.id,
            site_id=site.id,
            trial_id=trial.id,
            status=EnquiryStatus.RESPONSE_SENT.value,
            preferred_contact_method="EMAIL",
            patient_message="[DEMO] Requesting general study information.",
            consent_given=True,
            consent_timestamp=now,
            consent_scope="trial_enquiry",
            consent_purpose="initial_coordinator_contact",
            submitted_at=now,
            received_at=now,
        )
        db.add(enquiry)
        db.flush()
        db.add(
            EnquiryMessage(
                id=generate_uuid(),
                enquiry_id=enquiry.id,
                sender_user_id=coord_user.id,
                sender_type="STAFF",
                body=(
                    "[DEMO] Thank you for your enquiry. "
                    "Final eligibility requires investigator review."
                ),
                visible_to_patient=True,
            )
        )

    db.commit()
    return {
        "patient_email": patient_user.email,
        "coordinator_email": coord_user.email,
        "admin_email": admin_user.email,
        "trial_registry_id": trial.registry_id,
        "institution_id": inst.id,
        "site_id": site.id,
        "enquiry_id": enquiry.id,
    }


def main() -> int:
    session = get_session_factory()()
    try:
        summary = seed_demo_data(session)
        print("Synthetic demo seed complete:")
        for key, value in summary.items():
            print(f"  {key}: {value}")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
