from __future__ import annotations

from types import SimpleNamespace

from aegis.llm.vertex import build_tools, parse_generate_response


def test_vertex_tool_schema_builds() -> None:
    tools = build_tools()
    declarations = tools[0].function_declarations
    names = [item.name for item in declarations]
    assert names == [
        "query_facility_emissions",
        "search_approved_documents",
        "convert_units",
    ]


def test_parse_function_call_and_text() -> None:
    response = SimpleNamespace(
        usage_metadata=SimpleNamespace(prompt_token_count=120, candidates_token_count=18),
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            function_call=SimpleNamespace(
                                name="query_facility_emissions",
                                args={"facility": "fac-cedar-bluff", "year": 2023},
                            ),
                            text=None,
                        )
                    ]
                )
            )
        ],
    )
    turn = parse_generate_response(response, "gemini-3.5-flash-lite")
    assert turn.tool_calls[0].name == "query_facility_emissions"
    assert turn.tool_calls[0].arguments["year"] == 2023
    assert turn.prompt_tokens == 120
    assert turn.text is None
