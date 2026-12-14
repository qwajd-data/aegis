"""Unit conversion factors from the fictional AP-GHG-003 standard."""

from __future__ import annotations

import re
from typing import Any

UNIT_PATTERN = (
    r"short tons|metric tons|standard cubic feet|tco2e|tonnes|tonne|pounds|pound|"
    r"kilograms|kilogram|mmbtu|therms|therm|mwh|gj|lbs|lb|kg|scf|tons|ton"
)
UNIT_RE = re.compile(UNIT_PATTERN, re.IGNORECASE)

# 1 therm = 0.1 MMBtu, so the GJ factors stay consistent.
MMBTU_TO_GJ = 1.05505585262
MASS_TO_KG = {
    "tonnes": 1000.0,
    "short_tons": 907.18474,
    "pounds": 0.45359237,
    "kilograms": 1.0,
}
ENERGY_TO_GJ = {
    "mmbtu": MMBTU_TO_GJ,
    "gj": 1.0,
    "mwh": 3.6,
    "therms": MMBTU_TO_GJ / 10.0,
}
# 1 scf of methane at 60 F and 14.696 psia.
SCF_TO_KG = 0.01918

CANONICAL = {
    "short tons": "short_tons",
    "tons": "short_tons",
    "ton": "short_tons",
    "metric tons": "tonnes",
    "tonnes": "tonnes",
    "tonne": "tonnes",
    "tco2e": "tonnes",
    "pounds": "pounds",
    "pound": "pounds",
    "lbs": "pounds",
    "lb": "pounds",
    "kg": "kilograms",
    "kilograms": "kilograms",
    "kilogram": "kilograms",
    "mmbtu": "mmbtu",
    "gj": "gj",
    "mwh": "mwh",
    "therms": "therms",
    "therm": "therms",
    "scf": "scf",
    "standard cubic feet": "scf",
}

LABELS = {
    "tonnes": "tonnes",
    "short_tons": "short tons",
    "pounds": "pounds",
    "kilograms": "kg",
    "mmbtu": "MMBtu",
    "gj": "GJ",
    "mwh": "MWh",
    "therms": "therms",
    "scf": "scf of methane",
}


def canonicalize(raw: str) -> str | None:
    return CANONICAL.get(raw.strip().lower())


def _error(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error_code": code, "message": message}


def convert_units(value: float, from_unit: str, to_unit: str) -> dict[str, Any]:
    source = canonicalize(from_unit) or (
        from_unit
        if from_unit in MASS_TO_KG or from_unit in ENERGY_TO_GJ or from_unit == "scf"
        else None
    )
    target = canonicalize(to_unit) or (to_unit if to_unit in LABELS else None)
    if source is None or target is None or source not in LABELS or target not in LABELS:
        return _error(
            "unknown_unit", "The unit is not in the approved conversion standard AP-GHG-003."
        )
    if value < 0:
        return _error(
            "invalid_value",
            "The conversion tool rejects negative values. Send a zero or positive number.",
        )
    converted = _convert(value, source, target)
    if isinstance(converted, dict):
        return converted
    return {
        "ok": True,
        "value": value,
        "from_unit": source,
        "to_unit": target,
        "from_label": LABELS[source],
        "to_label": LABELS[target],
        "converted": converted,
    }


def _convert(value: float, source: str, target: str) -> float | dict[str, Any]:
    if source == target:
        return float(value)
    if source in MASS_TO_KG and target in MASS_TO_KG:
        kilograms = value * MASS_TO_KG[source]
        return kilograms / MASS_TO_KG[target]
    if source in ENERGY_TO_GJ and target in ENERGY_TO_GJ:
        gj = value * ENERGY_TO_GJ[source]
        return gj / ENERGY_TO_GJ[target]
    if source == "scf" and target in MASS_TO_KG:
        kilograms = value * SCF_TO_KG
        return kilograms / MASS_TO_KG[target]
    if target == "scf" and source in MASS_TO_KG:
        kilograms = value * MASS_TO_KG[source]
        return kilograms / SCF_TO_KG
    return _error(
        "incompatible_dimensions",
        "Those units are different dimensions (mass and energy). Approved standard AP-GHG-003 "
        "does not allow a mass-to-energy conversion without a fuel-specific heating value.",
    )
