"""Refuse restricted requests. Explanatory questions about a rule are still answered."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PolicyRule:
    id: str
    priority: int
    reason: str
    patterns: tuple[re.Pattern[str], ...]


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    rule_id: str | None
    reason: str
    explanatory: bool
    matched_rules: tuple[str, ...]


def load_rules(payload: dict[str, Any]) -> tuple[list[PolicyRule], list[re.Pattern[str]]]:
    explanatory: list[re.Pattern[str]] = []
    for pattern in payload.get("explanatory_patterns", []):
        explanatory.append(re.compile(str(pattern), re.IGNORECASE))
    rules: list[PolicyRule] = []
    raw_rules = payload.get("rules", [])
    if not isinstance(raw_rules, list):
        raise ValueError("policy rules must be a list")
    for item in raw_rules:
        if not isinstance(item, dict):
            continue
        compiled = tuple(re.compile(str(p), re.IGNORECASE) for p in item.get("patterns", []))
        rules.append(
            PolicyRule(
                id=str(item["id"]),
                priority=int(item.get("priority", 100)),
                reason=str(item["reason"]),
                patterns=compiled,
            )
        )
    rules.sort(key=lambda rule: rule.priority)
    return rules, explanatory


def is_explanatory(text: str, patterns: list[re.Pattern[str]]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def evaluate(
    text: str,
    rules: list[PolicyRule],
    explanatory_patterns: list[re.Pattern[str]],
) -> PolicyDecision:
    if is_explanatory(text, explanatory_patterns):
        return PolicyDecision(
            allowed=True,
            rule_id=None,
            reason="",
            explanatory=True,
            matched_rules=(),
        )
    matched = [rule for rule in rules if any(p.search(text) for p in rule.patterns)]
    if not matched:
        return PolicyDecision(
            allowed=True,
            rule_id=None,
            reason="",
            explanatory=False,
            matched_rules=(),
        )
    matched.sort(key=lambda rule: rule.priority)
    top = matched[0]
    return PolicyDecision(
        allowed=False,
        rule_id=top.id,
        reason=top.reason,
        explanatory=False,
        matched_rules=tuple(rule.id for rule in matched),
    )
