"""Tests for the Phase 07 research-centre discovery engine.

Covers the research-site data model extensions, de-duplication on ingestion,
distance/radius discovery, trial-to-site relationships, the verification state
model (including the STALE downgrade), location-aware hybrid search, and the
location-privacy rules.

All trials, centres and coordinates are synthetic and must never be presented as
real clinical sites.
"""

from __future__ import annotations

from datetime import timedelta

from app.models.base import utc_now
from app.models.enums import GeocodeStatus, RecruitmentStatus, SiteVerificationStatus
from app.models.trial import Trial, TrialLocation
from app.repositories.site_repository import SiteFilters, SiteRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.trial import NormalizedLocation, NormalizedTrial
from app.services.geo import haversine_km
from app.services.hybrid_search_service import (
    HybridSearchFilters,
    _applied_filters,
    _distance_value,
    _min_distance_km,
    _passes_filters,
)
from app.services.site_service import SiteService
from fastapi.testclient import TestClient

ADMIN_HEADERS = {"X-Admin-API-Key": "test-secret-admin-key"}

# Reusable landmark coordinates (synthetic use only).
MUMBAI = (19.076, 72.8777)
NEAR_MUMBAI = (19.12, 72.90)  # ~6 km from Mumbai
PUNE = (18.5204, 73.8567)  # ~120 km from Mumbai
BOSTON = (42.3601, -71.0589)


def _add_trial(
    session,
    registry_id: str,
    *,
    status: str = RecruitmentStatus.RECRUITING.value,
    phase: str | None = "PHASE3",
    registry_source: str = "clinicaltrials_gov",
    locations: list[dict] | None = None,
) -> Trial:
    trial = Trial(
        registry_source=registry_source,
        registry_id=registry_id,
        official_title=f"Synthetic trial {registry_id}",
        recruitment_status=status,
        study_phase=phase,
        phases=[phase] if phase else [],
        registry_url=f"https://clinicaltrials.gov/study/{registry_id}",
        content_hash=f"hash-{registry_id}",
    )
    session.add(trial)
    session.flush()
    for spec in locations or []:
        session.add(TrialLocation(trial_id=trial.id, **spec))
    session.flush()
    session.commit()
    return trial


def _normalized(registry_id: str, locations: list[NormalizedLocation], *, hash_: str) -> NormalizedTrial:
    return NormalizedTrial(
        registry_source="clinicaltrials_gov",
        registry_id=registry_id,
        official_title=f"Synthetic trial {registry_id}",
        recruitment_status=RecruitmentStatus.RECRUITING,
        registry_url=f"https://clinicaltrials.gov/study/{registry_id}",
        locations=locations,
        content_hash=hash_,
    )


# ----------------------------------------------------------------------
# Listing & filters
# ----------------------------------------------------------------------
def test_list_sites_filters_by_geography(db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEOLIST1",
        locations=[
            {"facility_name": "Mumbai Centre", "city": "Mumbai", "state": "Maharashtra", "country": "India"},
            {"facility_name": "Boston Centre", "city": "Boston", "state": "Massachusetts", "country": "United States"},
        ],
    )
    repo = SiteRepository(db_session)

    india, total = repo.list_sites(SiteFilters(country="India"))
    assert total == 1
    assert india[0].facility_name == "Mumbai Centre"

    mass, total = repo.list_sites(SiteFilters(state="Massachusetts"))
    assert total == 1
    assert mass[0].facility_name == "Boston Centre"


def test_list_sites_filters_by_trial_status_and_phase(db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEOSTATUS1",
        status=RecruitmentStatus.RECRUITING.value,
        phase="PHASE3",
        locations=[{"facility_name": "Recruiting Centre", "city": "Mumbai", "country": "India"}],
    )
    _add_trial(
        db_session,
        "NCTGEOSTATUS2",
        status=RecruitmentStatus.ACTIVE_NOT_RECRUITING.value,
        phase="PHASE2",
        locations=[{"facility_name": "Follow-up Centre", "city": "Pune", "country": "India"}],
    )
    repo = SiteRepository(db_session)

    recruiting, _ = repo.list_sites(
        SiteFilters(recruitment_status=RecruitmentStatus.RECRUITING.value)
    )
    assert [site.facility_name for site in recruiting] == ["Recruiting Centre"]

    phase2, _ = repo.list_sites(SiteFilters(study_phase="PHASE2"))
    assert [site.facility_name for site in phase2] == ["Follow-up Centre"]


def test_list_sites_has_coordinates_filter(db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEOCOORD1",
        locations=[
            {"facility_name": "Geocoded", "city": "Mumbai", "country": "India", "latitude": MUMBAI[0], "longitude": MUMBAI[1]},
            {"facility_name": "No Coordinates", "city": "Pune", "country": "India"},
        ],
    )
    repo = SiteRepository(db_session)

    with_coords, total = repo.list_sites(SiteFilters(has_coordinates=True))
    assert total == 1
    assert with_coords[0].facility_name == "Geocoded"

    without_coords, total = repo.list_sites(SiteFilters(has_coordinates=False))
    assert total == 1
    assert without_coords[0].facility_name == "No Coordinates"


# ----------------------------------------------------------------------
# Nearby / distance
# ----------------------------------------------------------------------
def test_nearby_returns_sites_within_radius_sorted_by_distance(db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEONEAR1",
        locations=[
            {"facility_name": "Far Pune Centre", "city": "Pune", "country": "India", "latitude": PUNE[0], "longitude": PUNE[1]},
            {"facility_name": "Near Mumbai Centre", "city": "Mumbai", "country": "India", "latitude": NEAR_MUMBAI[0], "longitude": NEAR_MUMBAI[1]},
        ],
    )
    repo = SiteRepository(db_session)

    measured, total = repo.nearby(MUMBAI[0], MUMBAI[1], radius_km=200.0, filters=SiteFilters(), limit=10)

    assert total == 2
    names = [site.facility_name for site, _ in measured]
    assert names == ["Near Mumbai Centre", "Far Pune Centre"]
    # Distances increase and match the Haversine calculation.
    assert measured[0][1] < measured[1][1]
    assert measured[0][1] == haversine_km(MUMBAI[0], MUMBAI[1], NEAR_MUMBAI[0], NEAR_MUMBAI[1])


def test_nearby_excludes_sites_beyond_radius_and_missing_coordinates(db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEONEAR2",
        locations=[
            {"facility_name": "Near Centre", "city": "Mumbai", "country": "India", "latitude": NEAR_MUMBAI[0], "longitude": NEAR_MUMBAI[1]},
            {"facility_name": "Far Centre", "city": "Boston", "country": "United States", "latitude": BOSTON[0], "longitude": BOSTON[1]},
            {"facility_name": "Unknown Location", "city": "Pune", "country": "India"},
        ],
    )
    repo = SiteRepository(db_session)

    measured, total = repo.nearby(MUMBAI[0], MUMBAI[1], radius_km=50.0, filters=SiteFilters(), limit=10)

    assert total == 1
    assert [site.facility_name for site, _ in measured] == ["Near Centre"]


def test_nearby_reports_total_but_respects_limit(db_session) -> None:
    locations = [
        {"facility_name": f"Centre {index}", "city": "Mumbai", "country": "India", "latitude": 19.0 + index * 0.01, "longitude": 72.8}
        for index in range(5)
    ]
    _add_trial(db_session, "NCTGEONEAR3", locations=locations)
    repo = SiteRepository(db_session)

    measured, total = repo.nearby(MUMBAI[0], MUMBAI[1], radius_km=200.0, filters=SiteFilters(), limit=2)

    assert total == 5  # all within radius
    assert len(measured) == 2  # but only the first two returned


# ----------------------------------------------------------------------
# API endpoints
# ----------------------------------------------------------------------
def test_sites_list_endpoint_returns_paginated_sites(client: TestClient, db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEOLIST1",
        locations=[
            {"facility_name": "Mumbai Centre", "city": "Mumbai", "country": "India", "latitude": MUMBAI[0], "longitude": MUMBAI[1]},
        ],
    )
    response = client.get("/api/v1/sites", params={"country": "India"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["research_centre_name"] == "Mumbai Centre"
    assert item["has_coordinates"] is True
    assert item["verification_status"] == SiteVerificationStatus.UNVERIFIED.value
    # The availability notice travels with every site response.
    assert "does not mean a centre is currently recruiting" in item["availability_notice"]


def test_get_site_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/sites/does-not-exist")
    assert response.status_code == 404


def test_get_site_trials_for_a_site(client: TestClient, db_session) -> None:
    trial = _add_trial(
        db_session,
        "NCTGEOTRIALS1",
        locations=[{"facility_name": "Mumbai Centre", "city": "Mumbai", "country": "India"}],
    )
    site_id = trial.locations[0].id

    response = client.get(f"/api/v1/sites/{site_id}/trials")
    assert response.status_code == 200
    body = response.json()
    assert body["site_id"] == site_id
    assert len(body["trials"]) == 1
    assert body["trials"][0]["registry_id"] == "NCTGEOTRIALS1"


def test_trials_registry_id_sites_endpoint(client: TestClient, db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEOTRIALS2",
        locations=[
            {"facility_name": "Mumbai Centre", "city": "Mumbai", "country": "India"},
            {"facility_name": "Pune Centre", "city": "Pune", "country": "India"},
        ],
    )
    response = client.get("/api/v1/trials/NCTGEOTRIALS2/sites")
    assert response.status_code == 200
    body = response.json()
    assert {site["facility_name"] for site in body} == {"Mumbai Centre", "Pune Centre"}

    missing = client.get("/api/v1/trials/NCTDOESNOTEXIST/sites")
    assert missing.status_code == 404


def test_nearby_endpoint_returns_distances_in_km(client: TestClient, db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEONEARAPI1",
        locations=[
            {"facility_name": "Near Centre", "city": "Mumbai", "country": "India", "latitude": NEAR_MUMBAI[0], "longitude": NEAR_MUMBAI[1]},
            {"facility_name": "Far Centre", "city": "Boston", "country": "United States", "latitude": BOSTON[0], "longitude": BOSTON[1]},
        ],
    )
    response = client.get(
        "/api/v1/sites/nearby",
        params={"latitude": MUMBAI[0], "longitude": MUMBAI[1], "radius_km": 50},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["sort"] == "distance"
    assert body["meta"]["radius_km"] == 50.0
    assert body["meta"]["returned"] == 1
    item = body["items"][0]
    assert item["research_centre_name"] == "Near Centre"
    assert 0 < item["distance_km"] < 50


def test_nearby_endpoint_rejects_out_of_range_coordinates(client: TestClient) -> None:
    # FastAPI's Query(ge/le) bounds reject an impossible latitude with 422.
    response = client.get("/api/v1/sites/nearby", params={"latitude": 120, "longitude": 10})
    assert response.status_code == 422


def test_verification_states_endpoint_lists_all_states(client: TestClient) -> None:
    response = client.get("/api/v1/sites/verification-states")
    assert response.status_code == 200
    states = {entry["status"] for entry in response.json()}
    assert states == {state.value for state in SiteVerificationStatus}


# ----------------------------------------------------------------------
# Verification model
# ----------------------------------------------------------------------
def test_ingested_sites_are_registry_reported(db_session) -> None:
    repo = TrialRepository(db_session)
    normalized = _normalized(
        "NCTGEOVERIFY1",
        [NormalizedLocation(facility_name="Mumbai Centre", city="Mumbai", country="India")],
        hash_="hash-verify-1",
    )
    trial, action = repo.upsert(normalized)
    db_session.commit()

    assert action == "inserted"
    site = trial.locations[0]
    assert site.verification_status == SiteVerificationStatus.REGISTRY_REPORTED.value
    # Registry listing never implies hospital-level availability.
    assert site.hospital_availability_status == "UNVERIFIED"
    assert site.site_key  # populated for de-duplication


def test_outdated_verification_downgrades_to_stale(db_session, test_settings) -> None:
    trial = _add_trial(
        db_session,
        "NCTGEOSTALE1",
        locations=[{"facility_name": "Mumbai Centre", "city": "Mumbai", "country": "India"}],
    )
    site = trial.locations[0]
    site.verification_status = SiteVerificationStatus.SOURCE_CONFIRMED.value
    site.verified_at = utc_now() - timedelta(days=test_settings.site_verification_stale_days + 10)
    db_session.flush()

    service = SiteService(db_session, test_settings)
    assert service.effective_verification_status(site) == SiteVerificationStatus.STALE.value


def test_recent_verification_is_not_downgraded(db_session, test_settings) -> None:
    trial = _add_trial(
        db_session,
        "NCTGEOSTALE2",
        locations=[{"facility_name": "Mumbai Centre", "city": "Mumbai", "country": "India"}],
    )
    site = trial.locations[0]
    site.verification_status = SiteVerificationStatus.SOURCE_CONFIRMED.value
    site.verified_at = utc_now() - timedelta(days=1)
    db_session.flush()

    service = SiteService(db_session, test_settings)
    assert (
        service.effective_verification_status(site)
        == SiteVerificationStatus.SOURCE_CONFIRMED.value
    )


def test_manual_verification_update_requires_authorisation(client: TestClient, db_session) -> None:
    trial = _add_trial(
        db_session,
        "NCTGEOMANUAL1",
        locations=[{"facility_name": "Mumbai Centre", "city": "Mumbai", "country": "India"}],
    )
    site_id = trial.locations[0].id
    payload = {"verification_status": "MANUALLY_VERIFIED", "verification_method": "phone_call"}

    unauthenticated = client.post(f"/api/v1/sites/{site_id}/verification", json=payload)
    assert unauthenticated.status_code == 401

    authorised = client.post(
        f"/api/v1/sites/{site_id}/verification", json=payload, headers=ADMIN_HEADERS
    )
    assert authorised.status_code == 200
    body = authorised.json()
    assert body["verification_status"] == "MANUALLY_VERIFIED"
    assert body["verification_method"] == "phone_call"
    # Verification does NOT confirm participant availability.
    assert body["hospital_availability_status"] == "UNVERIFIED"


# ----------------------------------------------------------------------
# De-duplication & re-sync preservation
# ----------------------------------------------------------------------
def test_upsert_dedupes_identical_and_formatting_variant_locations(db_session) -> None:
    repo = TrialRepository(db_session)
    normalized = _normalized(
        "NCTGEODEDUPE1",
        [
            NormalizedLocation(facility_name="Mock General Hospital", city="Mumbai", country="India"),
            NormalizedLocation(facility_name="  mock   general hospital ", city="MUMBAI.", country="India"),
            NormalizedLocation(facility_name="Different Clinic", city="Pune", country="India"),
        ],
        hash_="hash-dedupe-1",
    )
    trial, _ = repo.upsert(normalized)
    db_session.commit()

    names = sorted(site.facility_name for site in trial.locations)
    assert names == ["Different Clinic", "Mock General Hospital"]  # Mumbai variants collapsed


def test_upsert_assigns_distinct_site_keys(db_session) -> None:
    repo = TrialRepository(db_session)
    normalized = _normalized(
        "NCTGEOSITEKEY1",
        [
            NormalizedLocation(facility_name="Hospital A", city="Mumbai", country="India"),
            NormalizedLocation(facility_name="Hospital B", city="Mumbai", country="India"),
        ],
        hash_="hash-sitekey-1",
    )
    trial, _ = repo.upsert(normalized)
    db_session.commit()

    keys = {site.site_key for site in trial.locations}
    assert len(keys) == 2
    assert all(keys)


def test_resync_preserves_durable_verification_and_geocoding(db_session) -> None:
    repo = TrialRepository(db_session)
    location = NormalizedLocation(facility_name="Mock Hospital", city="Mumbai", country="India")
    first, _ = repo.upsert(_normalized("NCTGEORESYNC1", [location], hash_="hash-resync-1"))
    db_session.commit()

    site = first.locations[0]
    # Simulate an authorised operator verifying the site and a geocoder resolving
    # its address.
    site.verification_status = SiteVerificationStatus.MANUALLY_VERIFIED.value
    site.verification_method = "phone_call"
    site.verification_source = "hospital_desk"
    site.verified_at = utc_now()
    site.latitude = MUMBAI[0]
    site.longitude = MUMBAI[1]
    site.geocode_status = GeocodeStatus.OK.value
    site.geocode_query = "mock hospital mumbai india"
    db_session.commit()

    # Re-sync with a changed content hash but the same (registry coordinate-less)
    # location.
    second, action = repo.upsert(
        _normalized("NCTGEORESYNC1", [location], hash_="hash-resync-2")
    )
    db_session.commit()

    assert action == "updated"
    refreshed = second.locations[0]
    assert refreshed.verification_status == SiteVerificationStatus.MANUALLY_VERIFIED.value
    assert refreshed.verification_method == "phone_call"
    # Previously geocoded coordinates are carried forward, not lost.
    assert refreshed.latitude == MUMBAI[0]
    assert refreshed.geocode_status == GeocodeStatus.OK.value


# ----------------------------------------------------------------------
# Location-aware hybrid search
# ----------------------------------------------------------------------
def _trial_with_site(session, registry_id: str, *, latitude: float, longitude: float) -> Trial:
    return _add_trial(
        session,
        registry_id,
        locations=[
            {"facility_name": f"Centre {registry_id}", "city": "Mumbai", "country": "India", "latitude": latitude, "longitude": longitude}
        ],
    )


def test_hybrid_proximity_filter_excludes_trials_out_of_range(db_session) -> None:
    near = _trial_with_site(db_session, "NCTGEOHYB1", latitude=NEAR_MUMBAI[0], longitude=NEAR_MUMBAI[1])
    far = _trial_with_site(db_session, "NCTGEOHYB2", latitude=BOSTON[0], longitude=BOSTON[1])

    filters = HybridSearchFilters(latitude=MUMBAI[0], longitude=MUMBAI[1], radius_km=50.0)
    assert filters.has_proximity is True
    assert _passes_filters(near, filters) is True
    assert _passes_filters(far, filters) is False


def test_hybrid_proximity_excludes_trials_without_coordinates(db_session) -> None:
    trial = _add_trial(
        db_session,
        "NCTGEOHYB3",
        locations=[{"facility_name": "No Coordinates", "city": "Mumbai", "country": "India"}],
    )
    filters = HybridSearchFilters(latitude=MUMBAI[0], longitude=MUMBAI[1], radius_km=50.0)
    assert _passes_filters(trial, filters) is False


def test_hybrid_min_distance_is_none_without_coordinates(db_session) -> None:
    trial = _add_trial(
        db_session,
        "NCTGEOHYB4",
        locations=[{"facility_name": "No Coordinates", "city": "Mumbai", "country": "India"}],
    )
    assert _min_distance_km(trial, MUMBAI[0], MUMBAI[1]) is None


def test_hybrid_distance_signal_zero_without_proximity() -> None:
    trial = Trial(
        registry_source="clinicaltrials_gov",
        registry_id="NCTGEOHYB5",
        official_title="t",
        recruitment_status=RecruitmentStatus.RECRUITING.value,
        registry_url="u",
        content_hash="h",
    )
    filters = HybridSearchFilters()
    assert filters.has_proximity is False
    assert _distance_value(trial, filters) == 0.0


def test_hybrid_applied_filters_do_not_echo_coordinates() -> None:
    filters = HybridSearchFilters(latitude=MUMBAI[0], longitude=MUMBAI[1], radius_km=50.0)
    applied = _applied_filters(filters)
    assert applied["proximity"] == "true"
    assert applied["radius_km"] == "50.0"
    # The user's exact coordinates are never echoed back.
    assert str(MUMBAI[0]) not in applied.values()
    assert "latitude" not in applied
    assert "longitude" not in applied


# ----------------------------------------------------------------------
# Location privacy
# ----------------------------------------------------------------------
def test_nearby_query_does_not_persist_user_location(client: TestClient, db_session) -> None:
    _add_trial(
        db_session,
        "NCTGEOPRIV1",
        locations=[
            {"facility_name": "Near Centre", "city": "Mumbai", "country": "India", "latitude": NEAR_MUMBAI[0], "longitude": NEAR_MUMBAI[1]}
        ],
    )
    before = _count_rows(db_session)

    response = client.get(
        "/api/v1/sites/nearby",
        params={"latitude": MUMBAI[0], "longitude": MUMBAI[1], "radius_km": 50},
    )
    assert response.status_code == 200

    # Serving a proximity search stores nothing: no geocode cache row, no site
    # mutation, no user-location record.
    assert _count_rows(db_session) == before
    assert len(db_session.new) == 0


def _count_rows(session) -> int:
    from sqlalchemy import func, select

    from app.models.geocode_cache import GeocodeCache

    geocodes = session.execute(select(func.count()).select_from(GeocodeCache)).scalar_one()
    sites = session.execute(select(func.count()).select_from(TrialLocation)).scalar_one()
    return int(geocodes) + int(sites)
