"""Keep model processing inside the approved region allowlist."""

from __future__ import annotations

import re
from dataclasses import dataclass

_REGION = re.compile(
    r"\b((?:us|europe|asia|australia|southamerica|northamerica|me|africa)-[a-z]+[0-9]{1,2})\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RegionDecision:
    allowed: bool
    reason: str
    mentioned: tuple[str, ...]


def check_region(requested: str, message: str, allowed: tuple[str, ...]) -> RegionDecision:
    allow = {item.lower() for item in allowed}
    mentioned = tuple(dict.fromkeys(match.lower() for match in _REGION.findall(message)))
    blocked = [name for name in mentioned if name not in allow]
    requested_norm = requested.strip().lower()
    if requested_norm not in allow:
        blocked.append(requested_norm)
    if blocked:
        joined = ", ".join(allowed)
        return RegionDecision(
            allowed=False,
            reason=(
                f"Model processing is limited to {joined}. "
                f"Refused region: {', '.join(dict.fromkeys(blocked))}."
            ),
            mentioned=mentioned,
        )
    return RegionDecision(allowed=True, reason="", mentioned=mentioned)
