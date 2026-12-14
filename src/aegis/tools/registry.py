"""Tool specs shared by the fake model and the Vertex Gemini client."""

from __future__ import annotations

from typing import Any

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "query_facility_emissions",
        "description": (
            "Query the approved facility emissions warehouse. Data is synthetic. "
            "Filter by facility id or name, calendar year, scope1 or scope2, and gas "
            "CO2, CH4, or N2O. Omit facility to return every facility. Omit gas to "
            "return every gas so CO2e can be summed. Do not invent figures."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "facility": {
                    "type": "string",
                    "description": "Facility id or name. Omit for all facilities.",
                },
                "year": {"type": "integer", "description": "Calendar year. Omit for all years."},
                "scope": {"type": "string", "enum": ["scope1", "scope2"]},
                "gas": {"type": "string", "enum": ["CO2", "CH4", "N2O"]},
            },
        },
    },
    {
        "name": "search_approved_documents",
        "description": (
            "Retrieve passages from the approved Ashford Pine GHG and AI-use corpus. "
            "Use this for methods, standards, policy, and citation questions. "
            "Answer only from the returned passages and cite the doc_id."
        ),
        "parameters": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {"type": "string", "description": "The analyst's question."},
                "limit": {"type": "integer", "description": "Maximum passages. Default 3."},
            },
        },
    },
    {
        "name": "convert_units",
        "description": (
            "Convert a value using approved mass, energy, or methane-volume factors "
            "from AP-GHG-003. Refuse mass-to-energy conversions and negative values."
        ),
        "parameters": {
            "type": "object",
            "required": ["value", "from_unit", "to_unit"],
            "properties": {
                "value": {"type": "number"},
                "from_unit": {"type": "string"},
                "to_unit": {"type": "string"},
            },
        },
    },
]
