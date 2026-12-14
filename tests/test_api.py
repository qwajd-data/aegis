from __future__ import annotations

from fastapi.testclient import TestClient

from aegis.api.app import create_app


def test_health_and_query(settings) -> None:
    client = TestClient(create_app(settings))
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["simulated"] is True
    assert body["llm_mode"] == "fake"
    assert body["allowed_regions"] == ["us-central1", "us-south1"]

    response = client.post(
        "/v1/agent/query",
        json={
            "message": "What were Cedar Bluff Generating Station Scope 1 CO2e emissions in 2023?",
            "project_id": "apu-emissions-ops",
            "user_id": "analyst.rivera",
            "region": "us-central1",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["decision"] == "allow"
    assert payload["trace"][1]["tool"] == "query_facility_emissions"
    assert "Cedar Bluff" in payload["answer"]

    summary = client.get("/v1/audit/summary")
    assert summary.status_code == 200
    rollup = summary.json()
    assert rollup["by_project"][0]["project_id"] == "apu-emissions-ops"
    assert rollup["by_project"][0]["tokens"] > 0


def test_validation_and_model_failure(settings) -> None:
    client = TestClient(create_app(settings))
    bad = client.post(
        "/v1/agent/query",
        json={"message": "hi", "project_id": "NOT VALID", "user_id": "analyst.rivera"},
    )
    assert bad.status_code == 422

    from aegis.llm.base import LlmError

    app = create_app(settings)

    def explode(messages: list[object], tools: object = None) -> object:
        raise LlmError("down")

    app.state.orchestrator._llm.complete = explode  # type: ignore[method-assign]
    failed = TestClient(app).post(
        "/v1/agent/query",
        json={
            "message": "What were Cedar Bluff Generating Station Scope 1 CO2e emissions in 2023?",
            "project_id": "apu-emissions-ops",
            "user_id": "analyst.rivera",
        },
    )
    assert failed.status_code == 503
