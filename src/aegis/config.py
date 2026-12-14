"""Runtime settings. Defaults run the local demo with no cloud credentials."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from aegis.paths import find_root


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    root: Path
    llm_mode: str
    data_backend: str
    rag_mode: str
    region: str
    allowed_regions: tuple[str, ...]
    model: str
    gcp_project: str
    model_location: str
    bq_dataset: str
    bq_table: str
    rag_corpus: str
    reject_unknown_projects: bool
    host: str
    port: int
    max_steps: int
    audit_path: Path | None

    @property
    def simulated(self) -> bool:
        return self.llm_mode != "vertex"


@lru_cache
def get_settings() -> Settings:
    root = find_root()
    audit_raw = os.environ.get("AEGIS_AUDIT_LOG", "").strip()
    allowed = tuple(
        part.strip()
        for part in os.environ.get("AEGIS_ALLOWED_REGIONS", "us-central1,us-south1").split(",")
        if part.strip()
    )
    return Settings(
        root=root,
        llm_mode=os.environ.get("AEGIS_LLM_MODE", "fake").strip().lower(),
        data_backend=os.environ.get("AEGIS_DATA_BACKEND", "duckdb").strip().lower(),
        rag_mode=os.environ.get("AEGIS_RAG_MODE", "local").strip().lower(),
        region=os.environ.get("AEGIS_REGION", "us-central1").strip(),
        allowed_regions=allowed,
        model=os.environ.get("AEGIS_MODEL", "gemini-3.5-flash-lite").strip(),
        gcp_project=os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip(),
        model_location=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1").strip(),
        bq_dataset=os.environ.get("AEGIS_BQ_DATASET", "emissions_warehouse").strip(),
        bq_table=os.environ.get("AEGIS_BQ_TABLE", "facility_emissions").strip(),
        rag_corpus=os.environ.get("AEGIS_RAG_CORPUS", "").strip(),
        reject_unknown_projects=_flag("AEGIS_REJECT_UNKNOWN_PROJECTS"),
        host=os.environ.get("AEGIS_HOST", "127.0.0.1").strip(),
        port=int(os.environ.get("AEGIS_PORT", "8080")),
        max_steps=int(os.environ.get("AEGIS_MAX_STEPS", "6")),
        audit_path=Path(audit_raw) if audit_raw else None,
    )
