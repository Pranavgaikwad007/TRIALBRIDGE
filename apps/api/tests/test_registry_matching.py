from app.services.registry_matching import RegistryIdentity, compare_registry_identities


def test_exact_identity_requires_registry():
    a = RegistryIdentity("ctgov", "NCT123")
    assert compare_registry_identities(a, RegistryIdentity("CTGOV", "nct123")).confidence == "exact"
    assert compare_registry_identities(a, RegistryIdentity("CTRI", "NCT123")).confidence == "none"


def test_cross_reference_requires_review():
    a = RegistryIdentity("CTRI", "CTRI/123", secondary_identifiers=(("CTGOV", "NCT123"),))
    b = RegistryIdentity("CTGOV", "NCT123")
    assert compare_registry_identities(a, b).confidence == "review"
    assert compare_registry_identities(b, a).confidence == "review"


def test_title_never_establishes_identity():
    a = RegistryIdentity("CTRI", "1", "A study", conditions=("Asthma",))
    b = RegistryIdentity("CTGOV", "2", "A study", conditions=("asthma",))
    evidence = compare_registry_identities(a, b)
    assert evidence.confidence == "review"
    assert "shared condition" in evidence.reasons
