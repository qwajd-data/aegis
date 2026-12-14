"""Assertions shared by the offline evals."""

from __future__ import annotations

import json

from aegis.agent.types import AgentResult
from aegis.paths import find_root

ROOT = find_root()
SCENARIOS = json.loads((ROOT / "tests" / "fixtures" / "scenarios.json").read_text(encoding="utf-8"))


def load_scenarios() -> list[dict[str, object]]:
    return SCENARIOS


def assert_scenario(result: AgentResult, scenario: dict[str, object]) -> None:
    decision = result.decision
    trace = result.trace
    citations = result.citations
    answer = result.answer
    redacted = result.redacted_message
    redactions = result.redactions
    assert decision == scenario["decision"], scenario["id"]
    tools = [step["tool"] for step in trace if step.get("kind") == "tool"]
    assert tools == scenario["tools"], scenario["id"]
    if "tool_status" in scenario:
        statuses = [step["status"] for step in trace if step.get("kind") == "tool"]
        assert statuses == scenario["tool_status"], scenario["id"]
    if "args_include" in scenario:
        calls = [step for step in trace if step.get("kind") == "tool"]
        expected_args = scenario["args_include"]
        assert isinstance(expected_args, list)
        assert len(calls) == len(expected_args)
        for call, expected in zip(calls, expected_args, strict=True):
            assert isinstance(expected, dict)
            for key, value in expected.items():
                assert call["arguments"].get(key) == value, (scenario["id"], key, call["arguments"])
    if "refusal_id" in scenario:
        assert result.refusal_id == scenario["refusal_id"]
    citation_ids = [item["doc_id"] for item in citations]
    for doc_id in scenario.get("citations_include", []):
        assert doc_id in citation_ids, (scenario["id"], citation_ids)
    if scenario.get("citation_first") and citations:
        assert citations[0]["doc_id"] == scenario["citation_first"], citation_ids
    for needle in scenario.get("answer_contains", []):
        assert needle in answer, (scenario["id"], needle, answer)
    for needle in scenario.get("answer_excludes", []):
        assert needle not in answer
        assert needle not in redacted
    if "redactions" in scenario:
        kinds = sorted(item["type"] for item in redactions)
        assert kinds == sorted(scenario["redactions"])
    blob = json.dumps({"answer": answer, "trace": trace, "redacted": redacted})
    for needle in scenario.get("answer_excludes", []):
        assert needle not in blob
