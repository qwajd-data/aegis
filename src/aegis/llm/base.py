"""Model client protocol."""

from __future__ import annotations

from typing import Protocol

from aegis.agent.types import Message, ModelTurn
from aegis.tools.registry import TOOL_SPECS


class LlmError(RuntimeError):
    """The model call failed before a tool could run."""


class LlmClient(Protocol):
    model_name: str

    def complete(
        self, messages: list[Message], tools: list[dict[str, object]] | None = None
    ) -> ModelTurn:
        """Return either tool calls or a final answer."""


def tool_specs() -> list[dict[str, object]]:
    return TOOL_SPECS
