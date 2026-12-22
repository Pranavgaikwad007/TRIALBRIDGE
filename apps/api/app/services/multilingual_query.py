"""Local retrieval hints. Candidates are never patient diagnoses or eligibility facts."""

import re
import unicodedata

from pydantic import BaseModel, Field


class TermCandidate(BaseModel):
    original: str
    candidate: str
    ambiguous: bool = False


class QueryUnderstanding(BaseModel):
    original_query: str
    detected_language: str
    languages: list[str] = Field(default_factory=list)
    retrieval_query: str
    candidates: list[TermCandidate] = Field(default_factory=list)


# Retrieval vocabulary only. No terminology-system codes are assigned.
TERMS = {
    "शुगर की बीमारी": "diabetes", "मधुमेह": "diabetes", "diabetes": "diabetes",
    "मधुमेहाचा": "diabetes", "मधुमेहाचे": "diabetes", "डायबिटीज": "diabetes",
    "उच्च रक्तदाब": "hypertension", "हाई ब्लड प्रेशर": "hypertension",
    "high blood pressure": "hypertension", "जास्त रक्तदाब": "hypertension",
    "sugar ki bimari": "diabetes", "madhumeh": "diabetes",
    "bp": "blood pressure",
}
NEGATION = re.compile(r"\b(no|not|without|never|negative|denies)\b|नहीं|नही|नाही|नसले|नसून", re.I)


def understand_query(query: str, language: str | None = None) -> QueryUnderstanding:
    """Retain original text; append unambiguous dictionary hints only for retrieval."""
    normalized = unicodedata.normalize("NFC", query).strip()
    scripts: list[str] = []
    if re.search(r"[A-Za-z]", normalized):
        scripts.append("en")
    if re.search(r"[\u0900-\u097f]", normalized):
        if language in ("hi", "mr"):
            scripts.append(language)
        elif re.search(r"नाही|जास्त|मधुमेहाचा|मधुमेहाचे|आहे|आहेत", normalized):
            scripts.append("mr")
        elif re.search(r"नहीं|की बीमारी|हाई|है|के लिए", normalized):
            scripts.append("hi")
        else:
            scripts.append("hi/mr")
    candidates = []
    occupied: list[tuple[int, int]] = []
    for term, candidate in sorted(TERMS.items(), key=lambda item: -len(item[0])):
        pattern = re.escape(term)
        if term.isascii():
            pattern = rf"(?<!\w){pattern}(?!\w)"
        for match in re.finditer(pattern, normalized, re.I):
            if any(match.start() < end and match.end() > start for start, end in occupied):
                continue
            occupied.append(match.span())
            candidates.append(TermCandidate(original=match.group(), candidate=candidate))
    # Avoid adding positive terms to queries that express negation.
    hints = list(dict.fromkeys(c.candidate for c in candidates)) if not NEGATION.search(normalized) else []
    retrieval = normalized + (" " + " ".join(h for h in hints if h.casefold() not in normalized.casefold()) if hints else "")
    return QueryUnderstanding(original_query=query, detected_language="mixed" if len(scripts) > 1 else (scripts[0] if scripts else "unknown"), languages=scripts, retrieval_query=retrieval.strip(), candidates=candidates)
