"""Wire settings, data, and the orchestrator. Used by the API and the evals."""

from __future__ import annotations

from typing import Any

from aegis.agent.orchestrator import Orchestrator
from aegis.config import Settings, get_settings
from aegis.governance.audit import AuditLog
from aegis.governance.pii import load_patterns
from aegis.governance.policy import load_rules
from aegis.llm.base import LlmClient
from aegis.llm.fake import FakeGemini
from aegis.paths import load_json
from aegis.tools.emissions import BigQueryWarehouse, DuckDbWarehouse, EmissionsWarehouse
from aegis.tools.execute import ToolExecutor
from aegis.tools.regulations import LocalRegulationSearch, VertexRagSearch


def build_orchestrator(
    settings: Settings | None = None, audit: AuditLog | None = None
) -> Orchestrator:
    active = settings or get_settings()
    facilities_doc = load_json(active.root / "data" / "facilities.json")
    emissions_doc = load_json(active.root / "data" / "emissions.json")
    corpus_doc = load_json(active.root / "data" / "corpus.json")
    policy_doc = load_json(active.root / "data" / "policy_rules.json")
    pii_doc = load_json(active.root / "data" / "pii_patterns.json")
    tenant_doc = load_json(active.root / "data" / "tenants.json")
    facilities = _list(facilities_doc.get("facilities"))
    rows = _list(emissions_doc.get("rows"))
    documents = _list(corpus_doc.get("documents"))
    rules, explanatory = load_rules(policy_doc)
    patterns = load_patterns(pii_doc)
    tenant_ids = {
        str(item["project_id"])
        for item in _list(tenant_doc.get("tenants"))
        if isinstance(item, dict)
    }
    warehouse: EmissionsWarehouse
    if active.data_backend == "bigquery":
        warehouse = BigQueryWarehouse(
            active.gcp_project, active.bq_dataset, active.bq_table, active.region
        )
    else:
        warehouse = DuckDbWarehouse(facilities, rows)
    if active.rag_mode == "vertex":
        search: LocalRegulationSearch | VertexRagSearch = VertexRagSearch(
            active.gcp_project, active.model_location, active.rag_corpus
        )
    else:
        search = LocalRegulationSearch(documents)
    llm: LlmClient
    if active.llm_mode == "vertex":
        from aegis.llm.vertex import VertexGemini

        llm = VertexGemini(
            project=active.gcp_project,
            location=active.model_location,
            model=active.model,
            allowed_regions=active.allowed_regions,
        )
    else:
        llm = FakeGemini(facilities, explanatory)
    return Orchestrator(
        settings=active,
        llm=llm,
        tools=ToolExecutor(facilities, warehouse, search),
        audit=audit or AuditLog(path=active.audit_path),
        policy_rules=rules,
        explanatory=explanatory,
        pii_patterns=patterns,
        tenant_ids=tenant_ids,
    )


def _list(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]
