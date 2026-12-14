"""Redact a small set of personal-data patterns before the model and the audit log."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Redaction:
    type: str
    count: int


@dataclass(frozen=True)
class PiiPattern:
    type: str
    regex: re.Pattern[str]


def load_patterns(payload: dict[str, Any]) -> list[PiiPattern]:
    patterns: list[PiiPattern] = []
    raw = payload.get("patterns", [])
    if not isinstance(raw, list):
        raise ValueError("pii patterns must be a list")
    for item in raw:
        if not isinstance(item, dict):
            continue
        patterns.append(
            PiiPattern(
                type=str(item["type"]),
                regex=re.compile(str(item["regex"])),
            )
        )
    return patterns


def redact(text: str, patterns: list[PiiPattern]) -> tuple[str, list[Redaction]]:
    """Replace matches with stable tokens. Patterns run in the listed order."""
    redacted = text
    found: list[Redaction] = []
    for pattern in patterns:
        matches = list(pattern.regex.finditer(redacted))
        if not matches:
            continue
        found.append(Redaction(type=pattern.type, count=len(matches)))
        redacted = pattern.regex.sub(f"[REDACTED_{pattern.type}]", redacted)
    return redacted, found
