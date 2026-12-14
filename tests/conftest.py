"""Shared fixtures. Tests never call Vertex AI or BigQuery."""

from __future__ import annotations

import pytest

from aegis.config import Settings
from aegis.governance.audit import AuditLog
from aegis.paths import find_root
from aegis.runtime import build_orchestrator

ROOT = find_root()


@pytest.fixture
def settings() -> Settings:
    return Settings(
        root=ROOT,
        llm_mode="fake",
        data_backend="duckdb",
        rag_mode="local",
        region="us-central1",
        allowed_regions=("us-central1", "us-south1"),
        model="gemini-3.5-flash-lite",
        gcp_project="",
        model_location="us-central1",
        bq_dataset="emissions_warehouse",
        bq_table="facility_emissions",
        rag_corpus="",
        reject_unknown_projects=False,
        host="127.0.0.1",
        port=8080,
        max_steps=6,
        audit_path=None,
    )


@pytest.fixture
def audit() -> AuditLog:
    return AuditLog()


@pytest.fixture
def orchestrator(settings: Settings, audit: AuditLog):
    return build_orchestrator(settings, audit)
