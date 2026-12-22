"""Conservative evidence for cross-registry review. No title-only automatic links."""

from dataclasses import dataclass
from difflib import SequenceMatcher


@dataclass(frozen=True)
class RegistryIdentity:
    registry: str
    identifier: str
    title: str = ""
    secondary_identifiers: tuple[tuple[str, str], ...] = ()
    conditions: tuple[str, ...] = ()


@dataclass(frozen=True)
class MatchEvidence:
    confidence: str
    reasons: tuple[str, ...]


def compare_registry_identities(a: RegistryIdentity, b: RegistryIdentity) -> MatchEvidence:
    """Only explicit registry-qualified identifiers can establish identity.

    Secondary identifiers must be actual registry identifiers, never unqualified
    sponsor protocol numbers. All other evidence is advisory.
    """
    def identity(registry: str, identifier: str) -> tuple[str, str]:
        return registry.strip().upper(), identifier.strip().upper()

    aid, bid = identity(a.registry, a.identifier), identity(b.registry, b.identifier)
    if all(aid) and aid == bid:
        return MatchEvidence("exact", ("same registry identifier",))
    asecondary = {identity(*item) for item in a.secondary_identifiers if all(item)}
    bsecondary = {identity(*item) for item in b.secondary_identifiers if all(item)}
    if (all(aid) and aid in bsecondary) or (all(bid) and bid in asecondary):
        return MatchEvidence("review", ("explicit cross-registry reference",))
    title_a, title_b = " ".join(a.title.lower().split()), " ".join(b.title.lower().split())
    if title_a and title_b and SequenceMatcher(None, title_a, title_b).ratio() >= 0.85:
        conditions_a = {c.strip().casefold() for c in a.conditions if c.strip()}
        conditions_b = {c.strip().casefold() for c in b.conditions if c.strip()}
        reasons = ("similar title",)
        if conditions_a & conditions_b:
            reasons += ("shared condition",)
        return MatchEvidence("review", reasons)
    return MatchEvidence("none", ())
