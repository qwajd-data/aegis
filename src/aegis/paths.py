"""Locate the repository root whether the package is run from source or a container."""

from __future__ import annotations

import os
from pathlib import Path


def find_root() -> Path:
    override = os.environ.get("AEGIS_ROOT")
    if override:
        return Path(override).resolve()
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / "data" / "facilities.json").is_file():
            return candidate
    return Path.cwd()


def load_json(path: Path) -> dict[str, object]:
    import json

    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return payload
