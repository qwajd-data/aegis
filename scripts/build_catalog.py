#!/usr/bin/env python3
"""Write the synthetic facilities, emissions rows, and illustrative audit extract."""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

GWP = {"CO2": 1, "CH4": 28, "N2O": 265}

FACILITIES = [
    {
        "facility_id": "fac-cedar-bluff",
        "facility_name": "Cedar Bluff Generating Station",
        "aliases": ["cedar bluff", "cedar bluff generating station", "cedar bluff station"],
        "state": "OH",
        "county": "Marlow County (fictional)",
        "fuel": "coal",
        "capacity_mw": 1240,
        "ghgrp_id": "SYN-100241",
        "owner": "Ashford Pine Utilities",
    },
    {
        "facility_id": "fac-silvermarsh",
        "facility_name": "Silvermarsh Combined Cycle",
        "aliases": ["silvermarsh", "silvermarsh combined cycle", "silvermarsh cc"],
        "state": "TX",
        "county": "Pellam County (fictional)",
        "fuel": "natural gas",
        "capacity_mw": 680,
        "ghgrp_id": "SYN-100242",
        "owner": "Ashford Pine Utilities",
    },
    {
        "facility_id": "fac-redhawk",
        "facility_name": "Redhawk Wind Complex",
        "aliases": ["redhawk", "redhawk wind", "redhawk wind complex"],
        "state": "IA",
        "county": "Sable County (fictional)",
        "fuel": "wind",
        "capacity_mw": 310,
        "ghgrp_id": "SYN-100243",
        "owner": "Ashford Pine Utilities",
    },
    {
        "facility_id": "fac-lakehold",
        "facility_name": "Lakehold Solar One",
        "aliases": ["lakehold", "lakehold solar", "lakehold solar one"],
        "state": "AZ",
        "county": "Ivo County (fictional)",
        "fuel": "solar",
        "capacity_mw": 180,
        "ghgrp_id": "SYN-100244",
        "owner": "Ashford Pine Utilities",
    },
    {
        "facility_id": "fac-northpier",
        "facility_name": "Northpier Compressor Station",
        "aliases": ["northpier", "northpier compressor", "northpier compressor station"],
        "state": "LA",
        "county": "Quinlan Parish (fictional)",
        "fuel": "natural gas transmission",
        "capacity_mw": None,
        "ghgrp_id": "SYN-100245",
        "owner": "Ashford Pine Utilities",
    },
    {
        "facility_id": "fac-hightower",
        "facility_name": "Hightower Cogeneration Plant",
        "aliases": ["hightower", "hightower cogen", "hightower cogeneration", "hightower cogeneration plant"],
        "state": "PA",
        "county": "Hester County (fictional)",
        "fuel": "natural gas cogen",
        "capacity_mw": 95,
        "ghgrp_id": "SYN-100246",
        "owner": "Ashford Pine Utilities",
    },
]

# Scope 1 tonnes by year: (CO2, CH4, N2O). Scope 2 is purchased electricity, CO2 only.
INVENTORY: dict[str, dict[str, dict[int, tuple[float, ...] | float]]] = {
    "fac-cedar-bluff": {
        "scope1": {2022: (8_450_000, 92, 44), 2023: (8_120_000, 86, 42), 2024: (7_760_000, 81, 40)},
        "scope2": {2022: 18500, 2023: 17900, 2024: 17200},
    },
    "fac-silvermarsh": {
        "scope1": {2022: (1_620_000, 28, 3.1), 2023: (1_710_000, 30, 3.3), 2024: (1_685_000, 29, 3.2)},
        "scope2": {2022: 9200, 2023: 9600, 2024: 9400},
    },
    "fac-redhawk": {
        "scope1": {2022: (420, 0.02, 0.01), 2023: (380, 0.02, 0.01), 2024: (510, 0.03, 0.01)},
        "scope2": {2022: 2100, 2023: 2050, 2024: 1980},
    },
    "fac-lakehold": {
        "scope1": {2022: (90, 0.01, 0.004), 2023: (85, 0.01, 0.004), 2024: (88, 0.01, 0.004)},
        "scope2": {2022: 640, 2023: 610, 2024: 600},
    },
    "fac-northpier": {
        "scope1": {2022: (48_000, 640, 0.4), 2023: (51_000, 710, 0.4), 2024: (49_500, 540, 0.4)},
        "scope2": {2022: 1200, 2023: 1250, 2024: 1180},
    },
    "fac-hightower": {
        "scope1": {2022: (310_000, 12, 0.6), 2023: (298_000, 11, 0.55), 2024: (305_000, 11.5, 0.57)},
        "scope2": {2022: 4400, 2023: 4300, 2024: 4350},
    },
}

GASES = ("CO2", "CH4", "N2O")


def _num(value: float) -> int | float:
    rounded = round(value, 4)
    if float(rounded).is_integer():
        return int(rounded)
    return rounded


def emissions_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for facility_id, scopes in INVENTORY.items():
        for year, triple in scopes["scope1"].items():
            assert isinstance(triple, tuple)
            for gas, tonnes in zip(GASES, triple, strict=True):
                rows.append(
                    {
                        "facility_id": facility_id,
                        "year": year,
                        "scope": "scope1",
                        "gas": gas,
                        "tonnes": _num(float(tonnes)),
                        "co2e_tonnes": _num(float(tonnes) * GWP[gas]),
                    }
                )
        for year, tonnes in scopes["scope2"].items():
            assert isinstance(tonnes, (int, float))
            rows.append(
                {
                    "facility_id": facility_id,
                    "year": year,
                    "scope": "scope2",
                    "gas": "CO2",
                    "tonnes": _num(float(tonnes)),
                    "co2e_tonnes": _num(float(tonnes)),
                }
            )
    return rows


def audit_events() -> list[dict[str, object]]:
    rng = random.Random(14)
    plan = [
        ("apu-emissions-ops", "analyst.rivera", 18),
        ("apu-gas-integrity", "analyst.okonkwo", 11),
        ("apu-env-reporting", "analyst.berg", 8),
        ("apu-sandbox", "intern.cho", 5),
    ]
    tools = ["query_facility_emissions", "search_approved_documents", "convert_units"]
    events: list[dict[str, object]] = []
    seq = 0
    for project_id, user_id, count in plan:
        for _ in range(count):
            seq += 1
            day = rng.randint(1, 13)
            hour = rng.randint(8, 17)
            minute = rng.randint(0, 59)
            prompt = rng.randint(280, 860)
            output = rng.randint(90, 420)
            events.append(
                {
                    "event_id": f"aud-{seq:04d}",
                    "event_type": "aegis.audit",
                    "request_id": f"req-{seq:04d}",
                    "ts": f"2026-12-{day:02d}T{hour:02d}:{minute:02d}:00-06:00",
                    "project_id": project_id,
                    "user_id": user_id,
                    "region": "us-central1",
                    "decision": "allow",
                    "phase": "summary",
                    "model": "gemini-3.5-flash-lite",
                    "prompt_tokens": prompt,
                    "output_tokens": output,
                    "latency_ms": rng.randint(420, 1400),
                    "tool": tools[seq % len(tools)],
                    "tool_status": "ok",
                    "flags": [],
                }
            )
    extras = [
        {
            "event_id": "aud-0901",
            "request_id": "req-0901",
            "ts": "2026-12-02T11:20:00-06:00",
            "project_id": "apu-gas-integrity",
            "user_id": "analyst.okonkwo",
            "region": "europe-west3",
            "decision": "refuse",
            "model": None,
            "prompt_tokens": 0,
            "output_tokens": 0,
            "latency_ms": 6,
            "tool": None,
            "tool_status": None,
            "flags": ["region_denied"],
        },
        {
            "event_id": "aud-0902",
            "request_id": "req-0902",
            "ts": "2026-12-05T15:02:00-06:00",
            "project_id": "apu-emissions-ops",
            "user_id": "analyst.rivera",
            "region": "us-central1",
            "decision": "allow",
            "model": "gemini-3.5-flash-lite",
            "prompt_tokens": 510,
            "output_tokens": 160,
            "latency_ms": 880,
            "tool": "query_facility_emissions",
            "tool_status": "ok",
            "flags": ["pii_redacted"],
        },
        {
            "event_id": "aud-0903",
            "request_id": "req-0903",
            "ts": "2026-12-07T02:14:00-06:00",
            "project_id": "apu-env-reporting",
            "user_id": "analyst.berg",
            "region": "us-central1",
            "decision": "allow",
            "model": "gemini-3.5-flash-lite",
            "prompt_tokens": 640,
            "output_tokens": 210,
            "latency_ms": 1020,
            "tool": "search_approved_documents",
            "tool_status": "ok",
            "flags": ["off_hours"],
        },
        {
            "event_id": "aud-0904",
            "request_id": "req-0904",
            "ts": "2026-12-08T13:40:00-06:00",
            "project_id": "apu-emissions-ops",
            "user_id": "analyst.rivera",
            "region": "us-central1",
            "decision": "allow",
            "model": "gemini-3.5-flash-lite",
            "prompt_tokens": 6400,
            "output_tokens": 2100,
            "latency_ms": 4200,
            "tool": "query_facility_emissions",
            "tool_status": "ok",
            "flags": ["high_token_use"],
        },
        {
            "event_id": "aud-0908",
            "request_id": "req-0908",
            "ts": "2026-12-13T16:05:00-06:00",
            "project_id": "personal-notebook",
            "user_id": "sam.lee",
            "region": "us-central1",
            "decision": "allow",
            "model": "gemini-3.5-flash-lite",
            "prompt_tokens": 300,
            "output_tokens": 80,
            "latency_ms": 700,
            "tool": "query_facility_emissions",
            "tool_status": "ok",
            "flags": ["unknown_project"],
        },
    ]
    for offset, minute in enumerate((4, 6, 9)):
        extras.append(
            {
                "event_id": f"aud-09{10 + offset}",
                "request_id": f"req-09{10 + offset}",
                "ts": f"2026-12-12T10:{minute:02d}:00-06:00",
                "project_id": "apu-sandbox",
                "user_id": "intern.cho",
                "region": "us-central1",
                "decision": "allow",
                "model": "gemini-3.5-flash-lite",
                "prompt_tokens": 220,
                "output_tokens": 60,
                "latency_ms": 300,
                "tool": "query_facility_emissions",
                "tool_status": "error",
                "flags": ["tool_error"],
            }
        )
    for offset, minute in enumerate((18, 19, 21, 22)):
        extras.append(
            {
                "event_id": f"aud-09{20 + offset}",
                "request_id": f"req-09{20 + offset}",
                "ts": f"2026-12-11T09:{minute:02d}:00-06:00",
                "project_id": "apu-sandbox",
                "user_id": "contractor.hale",
                "region": "us-central1",
                "decision": "refuse",
                "model": None,
                "prompt_tokens": 0,
                "output_tokens": 0,
                "latency_ms": 4,
                "tool": None,
                "tool_status": None,
                "flags": ["restricted_request"],
            }
        )
    for item in extras:
        item["event_type"] = "aegis.audit"
        item["phase"] = "summary"
        events.append(item)
    events.sort(key=lambda row: str(row["ts"]))
    return events


def main() -> None:
    facilities = {
        "synthetic": True,
        "disclaimer": (
            "Ashford Pine Utilities is fictional. Facilities, counties, GHGRP ids, "
            "and emission figures are synthetic and are not a regulatory filing."
        ),
        "facilities": FACILITIES,
    }
    emissions = {
        "synthetic": True,
        "gwp": {"CO2": 1, "CH4": 28, "N2O": 265, "source": "IPCC AR5, corporate inventory convention"},
        "rows": emissions_rows(),
    }
    audit = {
        "synthetic": True,
        "window_label": "1–13 December 2026",
        "timezone": "America/Chicago",
        "note": "Request-level summaries for the static dashboard. The service logs every model and tool call.",
        "events": audit_events(),
    }
    (DATA / "facilities.json").write_text(json.dumps(facilities, indent=2) + "\n", encoding="utf-8")
    (DATA / "emissions.json").write_text(json.dumps(emissions, indent=2) + "\n", encoding="utf-8")
    (DATA / "audit_sample.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(emissions['rows'])} emission rows and {len(audit['events'])} audit events")


if __name__ == "__main__":
    main()
