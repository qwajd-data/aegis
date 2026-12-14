"""Vertex AI Gemini client with function calling. Automatic tool execution stays off.

Tool calls return here so the orchestrator can audit them and apply the same
executors used in the local demo.
"""

from __future__ import annotations

from typing import Any

from aegis.agent.prompts import SYSTEM_PROMPT
from aegis.agent.types import Message, ModelTurn, ToolCall
from aegis.llm.base import LlmError
from aegis.tools.registry import TOOL_SPECS


def build_tools() -> list[Any]:
    from google.genai import types

    declarations = []
    for spec in TOOL_SPECS:
        parameters = spec["parameters"]
        properties = {
            name: _schema(values) for name, values in parameters.get("properties", {}).items()
        }
        declarations.append(
            types.FunctionDeclaration(
                name=spec["name"],
                description=spec["description"],
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties=properties,
                    required=parameters.get("required"),
                ),
            )
        )
    return [types.Tool(function_declarations=declarations)]


def _schema(values: dict[str, Any]) -> Any:
    from google.genai import types

    kind = str(values.get("type", "string")).upper()
    enum = values.get("enum")
    return types.Schema(
        type=getattr(types.Type, kind, types.Type.STRING),
        description=values.get("description"),
        enum=enum,
    )


def parse_generate_response(response: Any, model: str) -> ModelTurn:
    usage = getattr(response, "usage_metadata", None)
    prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
    output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return ModelTurn(
            text="The model returned no candidates.",
            tool_calls=[],
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            model=model,
        )
    content = getattr(candidates[0], "content", None)
    parts = list(getattr(content, "parts", None) or [])
    calls: list[ToolCall] = []
    texts: list[str] = []
    for index, part in enumerate(parts):
        function_call = getattr(part, "function_call", None)
        name = getattr(function_call, "name", None) if function_call else None
        if name:
            raw_args = getattr(function_call, "args", None) or {}
            calls.append(ToolCall(id=f"call-{index + 1}", name=str(name), arguments=dict(raw_args)))
        text = getattr(part, "text", None)
        if text:
            texts.append(str(text))
    return ModelTurn(
        text="\n".join(texts) if texts and not calls else None,
        tool_calls=calls,
        prompt_tokens=prompt_tokens,
        output_tokens=output_tokens,
        model=model,
    )


class VertexGemini:
    def __init__(
        self, project: str, location: str, model: str, allowed_regions: tuple[str, ...]
    ) -> None:
        if location not in allowed_regions:
            raise LlmError(
                f"Refusing to construct a Vertex client in {location}. "
                f"Approved regions: {', '.join(allowed_regions)}."
            )
        if not project:
            raise LlmError("GOOGLE_CLOUD_PROJECT is required when AEGIS_LLM_MODE=vertex.")
        from google import genai
        from google.genai import types

        self._types = types
        self._client = genai.Client(vertexai=True, project=project, location=location)
        self.model_name = model
        self._location = location
        self._tools = build_tools()

    def complete(
        self, messages: list[Message], tools: list[dict[str, object]] | None = None
    ) -> ModelTurn:
        del tools
        types = self._types
        contents = _contents(messages, types)
        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    tools=self._tools,
                    temperature=0.1,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    tool_config=types.ToolConfig(
                        function_calling_config=types.FunctionCallingConfig(
                            mode=types.FunctionCallingConfigMode.AUTO
                        )
                    ),
                ),
            )
        except Exception as exc:  # noqa: BLE001 - surface a stable error to the audit log
            raise LlmError("The Vertex AI model request failed.") from exc
        return parse_generate_response(response, self.model_name)


def _contents(messages: list[Message], types: Any) -> list[Any]:
    contents: list[Any] = []
    for message in messages:
        if message.role == "user":
            contents.append(types.Content(role="user", parts=[types.Part(text=message.content)]))
        elif message.role == "assistant" and message.arguments is not None and message.tool_name:
            contents.append(
                types.Content(
                    role="model",
                    parts=[
                        types.Part(
                            function_call=types.FunctionCall(
                                name=message.tool_name,
                                args=message.arguments,
                            )
                        )
                    ],
                )
            )
        elif message.role == "tool" and message.tool_name:
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_function_response(
                            name=message.tool_name,
                            response=message.tool_result or {"ok": False},
                        )
                    ],
                )
            )
        elif message.role == "assistant" and message.content:
            contents.append(types.Content(role="model", parts=[types.Part(text=message.content)]))
    return contents
