#!/usr/bin/env python3
"""Copy the catalog the Python agent reads into the static demo."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = (
    "facilities.json",
    "emissions.json",
    "corpus.json",
    "policy_rules.json",
    "pii_patterns.json",
    "tenants.json",
    "audit_sample.json",
)


def main() -> None:
    destination = ROOT / "site" / "data"
    destination.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        shutil.copyfile(ROOT / "data" / name, destination / name)
    print(f"synced {len(NAMES)} files to {destination}")


if __name__ == "__main__":
    main()
