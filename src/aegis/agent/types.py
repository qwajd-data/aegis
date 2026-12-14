"""Shared agent message and result types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ModelTurn:
    text: str | None
    tool_calls: list[ToolCall]
    prompt_tokens: int
    output_tokens: int
    model: str


@dataclass
class Message:
    role: str
    content: str
    tool_name: str | None = None
    tool_call_id: str | None = None
    tool_result: dict[str, Any] | None = None
    arguments: dict[str, Any] | None = None


@dataclass
class AgentResult:
    decision: str
    answer: str
    refusal_id: str | None = None
    refusal_reason: str | None = None
    redactions: list[dict[str, int | str]] = field(default_factory=list)
    redacted_message: str = ""
    citations: list[dict[str, Any]] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    prompt_tokens: int = 0
    output_tokens: int = 0
    simulated: bool = True
    model: str = ""
    flags: list[str] = field(default_factory=list)
    request_id: str = ""
