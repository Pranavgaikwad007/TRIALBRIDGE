"""Parser for splitting free-text eligibility criteria into inclusion/exclusion lists."""

from __future__ import annotations

import re

INCLUSION_HEADING_RE = re.compile(
    r"^\s*(?:\*\*|__)?\s*(?:key\s+|main\s+)?inclusion\s+criteria\b.*?(?:\*\*|__)?\s*:?\s*$",
    re.IGNORECASE,
)
EXCLUSION_HEADING_RE = re.compile(
    r"^\s*(?:\*\*|__)?\s*(?:key\s+|main\s+)?exclusion\s+criteria\b.*?(?:\*\*|__)?\s*:?\s*$",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•–—]|\d+[.)]|[a-zA-Z][.)])\s+")


def _flush_item(target: list[str], parts: list[str]) -> None:
    if not parts:
        return
    combined = " ".join(part.strip() for part in parts if part.strip())
    combined = re.sub(r"\s+", " ", combined).strip()
    if combined:
        target.append(combined)
    parts.clear()


def parse_eligibility_criteria(raw_text: str | None) -> tuple[list[str], list[str]]:
    """Extract inclusion and exclusion bullet items from raw registry text.

    Always safe to call on missing or unstructured text. If no clear headings
    are found, returns empty lists so callers retain `eligibility_criteria_raw`
    without guessing or misclassifying criteria.
    """
    if not raw_text or not raw_text.strip():
        return [], []

    inclusion: list[str] = []
    exclusion: list[str] = []
    current_target: list[str] | None = None
    current_parts: list[str] = []

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            _flush_item(current_target, current_parts) if current_target is not None else None
            continue

        if INCLUSION_HEADING_RE.match(line):
            if current_target is not None:
                _flush_item(current_target, current_parts)
            current_target = inclusion
            continue

        if EXCLUSION_HEADING_RE.match(line):
            if current_target is not None:
                _flush_item(current_target, current_parts)
            current_target = exclusion
            continue

        if current_target is None:
            continue

        if BULLET_PREFIX_RE.match(raw_line):
            _flush_item(current_target, current_parts)
            cleaned = BULLET_PREFIX_RE.sub("", raw_line).strip()
            if cleaned:
                current_parts.append(cleaned)
        else:
            if current_parts:
                current_parts.append(line)
            else:
                current_parts.append(line)

    if current_target is not None:
        _flush_item(current_target, current_parts)

    return inclusion, exclusion
