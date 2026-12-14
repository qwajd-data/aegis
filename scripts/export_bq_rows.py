#!/usr/bin/env python3
"""Flatten the synthetic inventory to newline-delimited JSON for bq load."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    facilities = {
        item["facility_id"]: item["facility_name"]
        for item in json.loads((ROOT / "data" / "facilities.json").read_text())["facilities"]
    }
    rows = json.loads((ROOT / "data" / "emissions.json").read_text())["rows"]
    destination = ROOT / "var" / "facility_emissions.jsonl"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        for row in rows:
            flat = {
                "facility_id": row["facility_id"],
                "facility_name": facilities[row["facility_id"]],
                "year": row["year"],
                "scope": row["scope"],
                "gas": row["gas"],
                "tonnes": row["tonnes"],
                "co2e_tonnes": row["co2e_tonnes"],
            }
            handle.write(json.dumps(flat) + "\n")
    print(destination)


if __name__ == "__main__":
    main()
