"""Policy, then the model, then tools. Every model and tool call is audited."""

from __future__ import annotations

import time
import uuid
from typing import Any

from aegis.agent.types import AgentResult, Message
from aegis.config import Settings
from aegis.governance.audit import TOKEN_SPIKE, AuditLog, now_iso, off_hours
from aegis.governance.pii import PiiPattern, Redaction, redact
from aegis.governance.policy import PolicyRule, evaluate
from aegis.governance.region import check_region
from aegis.llm.base import LlmClient, LlmError
from aegis.textutil import sha256_text
from aegis.tools.execute import ToolExecutor


class Orchestrator:
    @property
    def model_name(self) -> str:
        return self._llm.model_name

    @property
    def audit(self) -> AuditLog:
        return self._audit

    def __init__(
        self,
        settings: Settings,
        llm: LlmClient,
        tools: ToolExecutor,
        audit: AuditLog,
        policy_rules: list[PolicyRule],
        explanatory: list[Any],
        pii_patterns: list[PiiPattern],
        tenant_ids: set[str],
    ) -> None:
        self._settings = settings
        self._llm = llm
        self._tools = tools
        self._audit = audit
        self._policy_rules = policy_rules
        self._explanatory = explanatory
        self._pii = pii_patterns
        self._tenants = tenant_ids

    def run(
        self,
        message: str,
        project_id: str,
        user_id: str,
        region: str,
    ) -> AgentResult:
        request_id = str(uuid.uuid4())
        redacted, redactions = redact(message, self._pii)
        flags: list[str] = []
        if redactions:
            flags.append("pii_redacted")
        if project_id not in self._tenants:
            flags.append("unknown_project")
            if self._settings.reject_unknown_projects:
                return self._refuse(
                    request_id=request_id,
                    project_id=project_id,
                    user_id=user_id,
                    region=region,
                    redacted=redacted,
                    redactions=redactions,
                    flags=flags,
                    rule_id="unknown_project",
                    reason="This project is not in the approved tenant catalog.",
                )
        region_decision = check_region(region, message, self._settings.allowed_regions)
        if not region_decision.allowed:
            flags.append("region_denied")
            return self._refuse(
                request_id=request_id,
                project_id=project_id,
                user_id=user_id,
                region=region,
                redacted=redacted,
                redactions=redactions,
                flags=flags,
                rule_id="region_not_allowed",
                reason=region_decision.reason,
            )
        policy = evaluate(redacted, self._policy_rules, self._explanatory)
        if not policy.allowed:
            flags.append("restricted_request")
            return self._refuse(
                request_id=request_id,
                project_id=project_id,
                user_id=user_id,
                region=region,
                redacted=redacted,
                redactions=redactions,
                flags=flags,
                rule_id=policy.rule_id or "restricted",
                reason=policy.reason,
            )

        trace: list[dict[str, Any]] = [
            {
                "kind": "policy",
                "decision": "allow",
                "explanatory": policy.explanatory,
                "redactions": [_redaction(item) for item in redactions],
            }
        ]
        messages = [Message(role="user", content=redacted)]
        prompt_tokens = 0
        output_tokens = 0
        citations: list[dict[str, Any]] = []
        answer = ""
        started = time.perf_counter()
        for _ in range(self._settings.max_steps):
            model_started = time.perf_counter()
            try:
                turn = self._llm.complete(messages)
            except LlmError:
                flags.append("model_error")
                self._audit_event(
                    request_id,
                    project_id,
                    user_id,
                    region,
                    "error",
                    "model",
                    flags,
                    model=self._llm.model_name,
                    latency_ms=_ms(model_started),
                )
                return AgentResult(
                    decision="error",
                    answer="The model request failed. No inventory figure was estimated.",
                    redactions=[_redaction(item) for item in redactions],
                    redacted_message=redacted,
                    trace=trace,
                    simulated=self._settings.simulated,
                    model=self._llm.model_name,
                    flags=flags,
                    request_id=request_id,
                )
            model_latency = _ms(model_started)
            prompt_tokens += turn.prompt_tokens
            output_tokens += turn.output_tokens
            model_flags = list(flags)
            if turn.prompt_tokens + turn.output_tokens >= TOKEN_SPIKE:
                model_flags.append("high_token_use")
                if "high_token_use" not in flags:
                    flags.append("high_token_use")
            self._audit_event(
                request_id,
                project_id,
                user_id,
                region,
                "allow",
                "model",
                model_flags,
                model=turn.model,
                prompt_tokens=turn.prompt_tokens,
                output_tokens=turn.output_tokens,
                latency_ms=model_latency,
            )
            if not turn.tool_calls:
                answer = turn.text or ""
                trace.append(
                    {
                        "kind": "model",
                        "model": turn.model,
                        "action": "answer",
                        "region": self._settings.model_location
                        if not self._settings.simulated
                        else self._settings.region,
                        "prompt_tokens": turn.prompt_tokens,
                        "output_tokens": turn.output_tokens,
                        "latency_ms": model_latency,
                    }
                )
                break
            call = turn.tool_calls[0]
            trace.append(
                {
                    "kind": "model",
                    "model": turn.model,
                    "action": "tool_call",
                    "tool": call.name,
                    "arguments": call.arguments,
                    "region": self._settings.region,
                    "prompt_tokens": turn.prompt_tokens,
                    "output_tokens": turn.output_tokens,
                    "latency_ms": model_latency,
                }
            )
            messages.append(
                Message(
                    role="assistant",
                    content="",
                    tool_name=call.name,
                    arguments=call.arguments,
                    tool_call_id=call.id,
                )
            )
            tool_started = time.perf_counter()
            result = self._safe_tool(call.name, call.arguments)
            tool_latency = _ms(tool_started)
            status = "ok" if result.get("ok") else "error"
            tool_flags = list(flags)
            if status == "error":
                tool_flags.append("tool_error")
                if "tool_error" not in flags:
                    flags.append("tool_error")
            self._audit_event(
                request_id,
                project_id,
                user_id,
                region,
                "allow",
                "tool",
                tool_flags,
                model=turn.model,
                tool=call.name,
                tool_status=status,
                latency_ms=tool_latency,
            )
            preview_rows = (result.get("rows") or [])[:8]
            if result.get("citations"):
                citations = _merge_citations(citations, result["citations"])
            trace.append(
                {
                    "kind": "tool",
                    "tool": call.name,
                    "arguments": call.arguments,
                    "status": status,
                    "latency_ms": tool_latency,
                    "error_code": result.get("error_code"),
                    "message": result.get("message"),
                    "sql": result.get("sql"),
                    "params": result.get("params"),
                    "backend": result.get("backend"),
                    "row_count": result.get("row_count"),
                    "rows": preview_rows,
                    "citations": result.get("citations") or [],
                    "converted": result.get("converted"),
                    "from_label": result.get("from_label"),
                    "to_label": result.get("to_label"),
                    "value": result.get("value"),
                }
            )
            messages.append(
                Message(
                    role="tool",
                    content="",
                    tool_name=call.name,
                    tool_call_id=call.id,
                    tool_result=result,
                )
            )
        else:
            answer = (
                "I stopped after the maximum number of tool steps. No further figure was estimated."
            )

        total_latency = _ms(started)
        self._audit_event(
            request_id,
            project_id,
            user_id,
            region,
            "allow",
            "summary",
            flags,
            model=self._llm.model_name,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            latency_ms=total_latency,
            tool=trace_tool(trace),
            tool_status="error" if "tool_error" in flags else "ok",
        )
        return AgentResult(
            decision="allow",
            answer=answer,
            redactions=[_redaction(item) for item in redactions],
            redacted_message=redacted,
            citations=citations,
            trace=trace,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            simulated=self._settings.simulated,
            model=self._llm.model_name,
            flags=flags,
            request_id=request_id,
        )

    def _safe_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        try:
            return self._tools.run(name, arguments)
        except Exception:
            return {
                "ok": False,
                "error_code": "tool_failure",
                "message": "The tool failed before it could return data. No figure was estimated.",
            }

    def _refuse(
        self,
        *,
        request_id: str,
        project_id: str,
        user_id: str,
        region: str,
        redacted: str,
        redactions: list[Redaction],
        flags: list[str],
        rule_id: str,
        reason: str,
    ) -> AgentResult:
        self._audit_event(
            request_id,
            project_id,
            user_id,
            region,
            "refuse",
            "summary",
            flags,
            tool=None,
            tool_status=None,
            prompt_sha256=sha256_text(redacted),
        )
        note = f"{reason} The request was not sent to the model."
        if redactions:
            kinds = ", ".join(sorted({item.type for item in redactions}))
            note += f" Personal data was redacted before the policy check: {kinds}."
        return AgentResult(
            decision="refuse",
            answer=note,
            refusal_id=rule_id,
            refusal_reason=reason,
            redactions=[_redaction(item) for item in redactions],
            redacted_message=redacted,
            simulated=self._settings.simulated,
            model=self._llm.model_name,
            flags=flags,
            request_id=request_id,
            trace=[
                {
                    "kind": "policy",
                    "decision": "refuse",
                    "rule_id": rule_id,
                    "reason": reason,
                    "redactions": [_redaction(item) for item in redactions],
                }
            ],
        )

    def _audit_event(
        self,
        request_id: str,
        project_id: str,
        user_id: str,
        region: str,
        decision: str,
        phase: str,
        flags: list[str],
        *,
        model: str | None = None,
        prompt_tokens: int = 0,
        output_tokens: int = 0,
        latency_ms: float = 0,
        tool: str | None = None,
        tool_status: str | None = None,
        prompt_sha256: str | None = None,
    ) -> None:
        event_flags = list(dict.fromkeys(flags))
        if (
            phase == "summary"
            and off_hours()
            and "off_hours" not in event_flags
            and decision == "allow"
        ):
            event_flags.append("off_hours")
        self._audit.record(
            {
                "event_id": str(uuid.uuid4()),
                "event_type": "aegis.audit",
                "request_id": request_id,
                "ts": now_iso(),
                "project_id": project_id,
                "user_id": user_id,
                "region": region,
                "decision": decision,
                "phase": phase,
                "model": model,
                "prompt_tokens": prompt_tokens,
                "output_tokens": output_tokens,
                "latency_ms": latency_ms,
                "tool": tool,
                "tool_status": tool_status,
                "flags": event_flags,
                "prompt_sha256": prompt_sha256,
            }
        )


def _redaction(item: Redaction) -> dict[str, int | str]:
    return {"type": item.type, "count": item.count}


def _ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


def _merge_citations(
    existing: list[dict[str, Any]], new_items: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    seen = {item.get("chunk_id") for item in existing}
    merged = list(existing)
    for item in new_items:
        if item.get("chunk_id") in seen:
            continue
        merged.append(item)
        seen.add(item.get("chunk_id"))
    return merged


def trace_tool(trace: list[dict[str, Any]]) -> str | None:
    tools = [str(item["tool"]) for item in trace if item.get("kind") == "tool"]
    if not tools:
        return None
    return tools[-1]
