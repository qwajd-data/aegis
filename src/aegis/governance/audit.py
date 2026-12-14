"""Structured audit events for Cloud Logging, plus an in-memory rollup for the demo."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

CHICAGO = ZoneInfo("America/Chicago")
ANOMALY_FLAGS = frozenset(
    {
        "region_denied",
        "high_token_use",
        "tool_error",
        "unknown_project",
        "off_hours",
        "model_error",
        "repeated_refusal",
    }
)
TOKEN_SPIKE = 4000
REFUSAL_BURST = 3


@dataclass
class AuditLog:
    path: Path | None = None
    events: list[dict[str, Any]] = field(default_factory=list)

    def record(self, event: dict[str, Any]) -> dict[str, Any]:
        line = {"severity": "INFO", "message": "aegis.audit", **event}
        print(json.dumps(line, default=str), flush=True)
        self.events.append(event)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, default=str) + "\n")
        return event

    def summary(self) -> dict[str, Any]:
        by_project: dict[str, dict[str, int]] = defaultdict(
            lambda: {"requests": 0, "tokens": 0, "refusals": 0, "model_calls": 0}
        )
        by_model: dict[str, int] = defaultdict(int)
        refusals_by_user: Counter[str] = Counter()
        anomalies: list[dict[str, Any]] = []
        controls = {"refusals": 0, "redactions": 0, "region_denials": 0}
        for event in self.events:
            project = str(event.get("project_id") or "")
            phase = event.get("phase")
            tokens = int(event.get("prompt_tokens") or 0) + int(event.get("output_tokens") or 0)
            flags = set(event.get("flags") or [])
            if phase == "model":
                by_project[project]["model_calls"] += 1
                by_project[project]["tokens"] += tokens
                model = event.get("model")
                if model:
                    by_model[str(model)] += tokens
            if phase == "summary":
                by_project[project]["requests"] += 1
                if event.get("decision") == "refuse":
                    by_project[project]["refusals"] += 1
                    controls["refusals"] += 1
                    refusals_by_user[str(event.get("user_id") or "")] += 1
            if "pii_redacted" in flags and phase == "summary":
                controls["redactions"] += 1
            if "region_denied" in flags and phase == "summary":
                controls["region_denials"] += 1
            interesting = flags & ANOMALY_FLAGS
            if "restricted_request" in flags and phase == "summary":
                interesting = set(interesting)
            if interesting and phase == "summary":
                anomalies.append(_anomaly_row(event, sorted(interesting)))
        for user, count in refusals_by_user.items():
            if count >= REFUSAL_BURST:
                anomalies.append(
                    {
                        "ts": None,
                        "project_id": None,
                        "user_id": user,
                        "flags": ["repeated_refusal"],
                        "detail": f"{count} restricted requests from {user} in this log",
                    }
                )
        projects = [
            {"project_id": key, **value}
            for key, value in sorted(
                by_project.items(), key=lambda item: item[1]["tokens"], reverse=True
            )
        ]
        return {
            "events": self.events[-100:],
            "by_project": projects,
            "by_model": [
                {"model": key, "tokens": value} for key, value in sorted(by_model.items())
            ],
            "anomalies": anomalies,
            "controls": controls,
        }


def _anomaly_row(event: dict[str, Any], flags: list[str]) -> dict[str, Any]:
    return {
        "ts": event.get("ts"),
        "project_id": event.get("project_id"),
        "user_id": event.get("user_id"),
        "flags": flags,
        "detail": _detail(event, flags),
    }


def _detail(event: dict[str, Any], flags: list[str]) -> str:
    if "region_denied" in flags:
        return f"Region {event.get('region')} is outside the allowlist"
    if "high_token_use" in flags:
        tokens = int(event.get("prompt_tokens") or 0) + int(event.get("output_tokens") or 0)
        return f"{tokens} tokens on one request"
    if "tool_error" in flags:
        return f"{event.get('tool')} returned an error"
    if "unknown_project" in flags:
        return f"Project {event.get('project_id')} is not in the tenant catalog"
    if "off_hours" in flags:
        return "Request outside 06:00–20:00 America/Chicago"
    if "model_error" in flags:
        return "The model call failed"
    return ", ".join(flags)


def now_iso() -> str:
    return datetime.now(CHICAGO).isoformat(timespec="seconds")


def off_hours(ts: datetime | None = None) -> bool:
    current = ts or datetime.now(CHICAGO)
    local = current.astimezone(CHICAGO)
    return local.hour < 6 or local.hour >= 20
