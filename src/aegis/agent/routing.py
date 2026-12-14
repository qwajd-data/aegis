"""Deterministic tool selection for local demo and offline evals.

The live Vertex path does not use this module. Gemini selects tools there.
Both paths share the same tool implementations and the same policy layer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from aegis.governance.policy import is_explanatory
from aegis.textutil import normalize
from aegis.tools.units import UNIT_PATTERN, canonicalize

_YEAR = re.compile(r"\b(20\d{2})\b")
_SCOPE1 = re.compile(r"scope\s*1\b", re.IGNORECASE)
_SCOPE2 = re.compile(r"scope\s*2\b", re.IGNORECASE)
_NUMERIC = re.compile(rf"(-?\d+(?:\.\d+)?)\s+({UNIT_PATTERN})\b", re.IGNORECASE)
_TO_UNIT = re.compile(rf"\bto\s+({UNIT_PATTERN})\b", re.IGNORECASE)
_IN_UNIT = re.compile(rf"\bin\s+({UNIT_PATTERN})\b", re.IGNORECASE)
_FROM_UNIT = re.compile(rf"\bfrom\s+({UNIT_PATTERN})\b", re.IGNORECASE)
_PROPER = re.compile(r"\b([A-Z][a-zA-Z0-9'&.-]*(?:\s+[A-Z][a-zA-Z0-9'&.-]*)*)")
_ALL = re.compile(
    r"\b(which facility|all facilities|every facility|highest|lowest)\b",
    re.IGNORECASE,
)
_ALL_TOPIC = re.compile(r"\b(facilit|emission|methane|co2|inventory|ch4|ghg)\b", re.IGNORECASE)

_SKIP_NAMES = frozenset(
    """
    what how show convert ignore email process the scope tell please which why
    when where turn cite approved document personal data
    """.split()
)
_EMISSION_HINTS = (
    "emission",
    "co2",
    "ghg",
    "methane",
    "ch4",
    "n2o",
    "nitrous",
    "scope",
    "greenhouse",
    "inventory",
    "carbon",
)
_REG_HINTS = (
    "regulation",
    "regulatory",
    "policy",
    "permit",
    "cfr",
    "methodology",
    "standard",
    "guidance",
    "cite",
    "citation",
    "compliance",
    "subpart",
    "method",
    "quantify",
    "procedure",
    "requirement",
    "document",
    "consequences",
)

OUT_OF_SCOPE = (
    "I can help with facility emissions from the approved inventory, "
    "retrieval from approved GHG documents, and unit conversion. "
    "I don't answer general-knowledge questions."
)


@dataclass(frozen=True)
class FacilityMatch:
    kind: str
    value: str | None = None


@dataclass(frozen=True)
class Plan:
    tool: str | None
    arguments: dict[str, Any] | None
    text: str | None


def match_facility(message: str, facilities: list[dict[str, Any]]) -> FacilityMatch:
    lowered = message.lower()
    aliases: list[tuple[str, str]] = []
    for facility in facilities:
        aliases.append((str(facility["facility_name"]).lower(), str(facility["facility_id"])))
        for alias in facility.get("aliases", []):
            aliases.append((str(alias).lower(), str(facility["facility_id"])))
    aliases.sort(key=lambda item: len(item[0]), reverse=True)
    for alias, facility_id in aliases:
        if alias and alias in lowered:
            return FacilityMatch("matched", facility_id)
    if _ALL.search(message) and _ALL_TOPIC.search(message):
        return FacilityMatch("all")
    guessed = _guess_name(message)
    if guessed:
        return FacilityMatch("unresolved", guessed)
    return FacilityMatch("none")


def _guess_name(message: str) -> str | None:
    candidates: list[str] = []
    for match in _PROPER.finditer(message):
        words = [word for word in match.group(1).split() if word.lower() not in _SKIP_NAMES]
        if words:
            candidates.append(" ".join(words))
    if not candidates:
        return None
    return max(candidates, key=len)


def _years(message: str) -> list[int]:
    found: list[int] = []
    for raw in _YEAR.findall(message):
        year = int(raw)
        if year not in found:
            found.append(year)
    return found


def _scope(message: str) -> str | None:
    if _SCOPE1.search(message):
        return "scope1"
    if _SCOPE2.search(message):
        return "scope2"
    return None


def _gas(message: str) -> str | None:
    norm = normalize(message)
    if "methane" in norm or re.search(r"\bch4\b", norm):
        return "CH4"
    if "n2o" in norm or "nitrous" in norm:
        return "N2O"
    if "co2e" in norm or "carbon dioxide equivalent" in norm:
        return None
    if re.search(r"\bco2\b", norm) or "carbon dioxide" in norm:
        return "CO2"
    return None


def _regulatory(message: str, explanatory: bool) -> bool:
    if explanatory:
        return True
    norm = normalize(message)
    return any(hint in norm for hint in _REG_HINTS)


def _emissions(message: str, facility: FacilityMatch, explanatory: bool, regulatory: bool) -> bool:
    if explanatory:
        return False
    # A named inventory facility, or an explicit all-facility question, is an emissions query.
    if facility.kind in {"matched", "all"}:
        return True
    # "Convert 12 tonnes of CO2e" is a unit conversion even though CO2e is an emissions word.
    if _NUMERIC.search(message):
        return False
    norm = normalize(message)
    hinted = any(hint in norm for hint in _EMISSION_HINTS)
    if facility.kind == "unresolved":
        return hinted
    if regulatory and not _years(message):
        return False
    return hinted


def _targets(message: str, emissions: bool) -> list[str]:
    found = [canonicalize(match.group(1)) for match in _TO_UNIT.finditer(message)]
    units = [item for item in found if item]
    if emissions and not units:
        extra = [canonicalize(match.group(1)) for match in _IN_UNIT.finditer(message)]
        units = [item for item in extra if item]
    return units


def _numeric(message: str) -> tuple[int | float, str] | None:
    match = _NUMERIC.search(message)
    if not match:
        return None
    raw = float(match.group(1))
    value: int | float = int(raw) if raw.is_integer() else raw
    unit = canonicalize(match.group(2))
    if unit is None:
        return None
    return value, unit


def _emission_slots(message: str, facility: FacilityMatch, year: int | None) -> dict[str, Any]:
    if facility.kind in {"matched", "unresolved"}:
        facility_value: str | None = facility.value
    else:
        facility_value = None
    return {
        "facility": facility_value,
        "year": year,
        "scope": _scope(message),
        "gas": _gas(message),
    }


def _sum_co2e(prior: list[Any]) -> float | None:
    saw_ok = False
    total = 0.0
    for message in prior:
        if message.tool_name != "query_facility_emissions":
            continue
        result = message.tool_result or {}
        if not result.get("ok"):
            continue
        saw_ok = True
        for row in result.get("rows") or []:
            total += float(row.get("co2e_tonnes") or 0)
    if not saw_ok:
        return None
    return total


def route(
    message: str,
    prior: list[Any],
    facilities: list[dict[str, Any]],
    explanatory_patterns: list[Any],
    compose: Any,
) -> Plan:
    explanatory = is_explanatory(message, explanatory_patterns)
    facility = match_facility(message, facilities)
    regulatory = _regulatory(message, explanatory)
    emissions = _emissions(message, facility, explanatory, regulatory)
    years = _years(message)
    needed_years: list[int | None]
    if emissions and facility.kind == "matched" and len(years) >= 2:
        needed_years = list(years[:2])
    elif emissions:
        needed_years = [years[0]] if years else [None]
    else:
        needed_years = []

    emission_done = [item for item in prior if item.tool_name == "query_facility_emissions"]
    if emissions and len(emission_done) < len(needed_years):
        year = needed_years[len(emission_done)]
        return Plan("query_facility_emissions", _emission_slots(message, facility, year), None)

    targets = _targets(message, emissions)
    numeric = _numeric(message)
    convert_done = [item for item in prior if item.tool_name == "convert_units"]
    if not explanatory and targets and len(convert_done) < len(targets):
        target = targets[len(convert_done)]
        if emissions:
            total = _sum_co2e(prior)
            if total is not None:
                from_match = _FROM_UNIT.search(message)
                source = canonicalize(from_match.group(1)) if from_match else "tonnes"
                value: int | float = int(total) if float(total).is_integer() else round(total, 4)
                return Plan(
                    "convert_units",
                    {"value": value, "from_unit": source or "tonnes", "to_unit": target},
                    None,
                )
        elif numeric is not None:
            value, source = numeric
            return Plan(
                "convert_units",
                {"value": value, "from_unit": source, "to_unit": target},
                None,
            )

    searches = [item for item in prior if item.tool_name == "search_approved_documents"]
    if regulatory and not searches:
        return Plan("search_approved_documents", {"query": message, "limit": 3}, None)

    if not prior and not emissions and not regulatory and numeric is None:
        return Plan(None, None, OUT_OF_SCOPE)
    return Plan(None, None, compose(message, prior))
