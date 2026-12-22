"""Text normalization and tokenization for BM25 keyword retrieval.

Tokenization is deliberately simple and dependency-free so CI never downloads a
model or a medical ontology. It lowercases text, splits on non-alphanumeric
characters, keeps numeric tokens (for example ``type 2`` or ``phase 3``), and
expands a **small, curated** set of common clinical abbreviations so that, for
example, ``t2dm`` and ``type 2 diabetes mellitus`` retrieve each other.

The abbreviation map is a pragmatic retrieval heuristic, **not** a medical
ontology, and is applied symmetrically to both indexed documents and queries so
matching stays consistent. It carries no clinical meaning.
"""

from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Curated clinical/common abbreviations. Values are expansion tokens appended to
# the original token (the original is always kept so exact keyword matches still
# score). Documented as a heuristic only — never a clinical interpretation.
_ABBREVIATIONS: dict[str, tuple[str, ...]] = {
    "t2dm": ("type", "2", "diabetes", "mellitus"),
    "t1dm": ("type", "1", "diabetes", "mellitus"),
    "dm": ("diabetes", "mellitus"),
    "htn": ("hypertension",),
    "copd": ("chronic", "obstructive", "pulmonary", "disease"),
    "chf": ("congestive", "heart", "failure"),
    "mi": ("myocardial", "infarction"),
    "nsclc": ("non", "small", "cell", "lung", "cancer"),
    "sclc": ("small", "cell", "lung", "cancer"),
    "hcc": ("hepatocellular", "carcinoma"),
    "crc": ("colorectal", "cancer"),
    "pcos": ("polycystic", "ovary", "syndrome"),
    "cvd": ("cardiovascular", "disease"),
    "cad": ("coronary", "artery", "disease"),
    "aki": ("acute", "kidney", "injury"),
    "ckd": ("chronic", "kidney", "disease"),
    "ra": ("rheumatoid", "arthritis"),
    "ms": ("multiple", "sclerosis"),
    "hiv": ("human", "immunodeficiency", "virus"),
    "tb": ("tuberculosis",),
    "icu": ("intensive", "care", "unit"),
    "ncct": ("non", "contrast", "computed", "tomography"),
    "mri": ("magnetic", "resonance", "imaging"),
}


def tokenize(text: str) -> list[str]:
    """Normalize and tokenize text into BM25 terms.

    Returns lowercased alphanumeric tokens with curated abbreviation expansions
    appended. Empty or non-string input yields an empty token list.
    """
    lowered = (text or "").lower()
    if not lowered:
        return []
    tokens: list[str] = []
    for token in _TOKEN_RE.findall(lowered):
        tokens.append(token)
        expansion = _ABBREVIATIONS.get(token)
        if expansion:
            tokens.extend(expansion)
    return tokens


__all__ = ["tokenize"]
