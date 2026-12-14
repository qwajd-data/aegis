"""Dispatch a model tool call to the warehouse, the corpus, or the calculator."""

from __future__ import annotations

from typing import Any

from aegis.tools.emissions import EmissionsWarehouse
from aegis.tools.regulations import LocalRegulationSearch, VertexRagSearch
from aegis.tools.units import convert_units


class ToolExecutor:
    def __init__(
        self,
        facilities: list[dict[str, Any]],
        warehouse: EmissionsWarehouse,
        search: LocalRegulationSearch | VertexRagSearch,
    ) -> None:
        self._facilities = facilities
        self._warehouse = warehouse
        self._search = search
        self._ids = {str(item["facility_id"]): item for item in facilities}
        self._aliases: dict[str, str] = {}
        for item in facilities:
            self._aliases[str(item["facility_name"]).lower()] = str(item["facility_id"])
            for alias in item.get("aliases", []):
                self._aliases[str(alias).lower()] = str(item["facility_id"])

    def run(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "query_facility_emissions":
            return self._emissions(arguments)
        if name == "search_approved_documents":
            query = str(arguments.get("query") or "")
            limit = int(arguments.get("limit") or 3)
            return self._search.search(query, limit)
        if name == "convert_units":
            raw_value = arguments.get("value")
            if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float, str)):
                return {
                    "ok": False,
                    "error_code": "invalid_value",
                    "message": "convert_units requires a numeric value.",
                }
            return convert_units(
                float(raw_value),
                str(arguments.get("from_unit") or ""),
                str(arguments.get("to_unit") or ""),
            )
        return {
            "ok": False,
            "error_code": "unknown_tool",
            "message": f"{name} is not an approved tool.",
        }

    def _emissions(self, arguments: dict[str, Any]) -> dict[str, Any]:
        raw = arguments.get("facility")
        facility_id: str | None
        if raw is None or str(raw).strip() == "":
            facility_id = None
        else:
            token = str(raw).strip()
            if token in self._ids:
                facility_id = token
            else:
                facility_id = self._aliases.get(token.lower())
            if facility_id is None:
                names = ", ".join(item["facility_name"] for item in self._facilities)
                return {
                    "ok": False,
                    "error_code": "unknown_facility",
                    "message": (
                        f"{token} is not in the approved facility inventory. Known facilities: {names}."
                    ),
                }
        year = arguments.get("year")
        scope = arguments.get("scope")
        gas = arguments.get("gas")
        return self._warehouse.query(
            facility_id,
            int(year) if year is not None else None,
            str(scope) if scope else None,
            str(gas) if gas else None,
        )
