"""Deterministic stand-in for Gemini Flash. Used by the local demo and CI evals."""

from __future__ import annotations

from typing import Any

from aegis.agent.compose import compose_answer
from aegis.agent.routing import route
from aegis.agent.types import Message, ModelTurn, ToolCall
from aegis.textutil import estimate_tokens


class FakeGemini:
    model_name = "fake-gemini-flash"

    def __init__(self, facilities: list[dict[str, Any]], explanatory_patterns: list[Any]) -> None:
        self._facilities = facilities
        self._explanatory = explanatory_patterns
        self._calls = 0

    def complete(
        self, messages: list[Message], tools: list[dict[str, object]] | None = None
    ) -> ModelTurn:
        del tools
        user = next(message.content for message in messages if message.role == "user")
        prior = [message for message in messages if message.role == "tool"]
        plan = route(user, prior, self._facilities, self._explanatory, compose_answer)
        self._calls += 1
        prompt_tokens = estimate_tokens(user) + 40 * len(prior)
        if plan.tool:
            call = ToolCall(
                id=f"call-{self._calls}",
                name=plan.tool,
                arguments=plan.arguments or {},
            )
            return ModelTurn(
                text=None,
                tool_calls=[call],
                prompt_tokens=prompt_tokens,
                output_tokens=36,
                model=self.model_name,
            )
        text = plan.text or ""
        return ModelTurn(
            text=text,
            tool_calls=[],
            prompt_tokens=prompt_tokens,
            output_tokens=estimate_tokens(text),
            model=self.model_name,
        )
