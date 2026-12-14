from __future__ import annotations

from aegis.paths import find_root, load_json
from aegis.tools.emissions import DuckDbWarehouse, build_bigquery_query
from aegis.tools.execute import ToolExecutor
from aegis.tools.regulations import LocalRegulationSearch, parse_rag_response
from aegis.tools.units import convert_units

ROOT = find_root()


def _executor() -> ToolExecutor:
    facilities = load_json(ROOT / "data" / "facilities.json")["facilities"]
    rows = load_json(ROOT / "data" / "emissions.json")["rows"]
    documents = load_json(ROOT / "data" / "corpus.json")["documents"]
    assert isinstance(facilities, list)
    assert isinstance(rows, list)
    assert isinstance(documents, list)
    return ToolExecutor(
        facilities, DuckDbWarehouse(facilities, rows), LocalRegulationSearch(documents)
    )


def test_cedar_bluff_scope1_total() -> None:
    result = _executor().run(
        "query_facility_emissions",
        {"facility": "Cedar Bluff", "year": 2023, "scope": "scope1"},
    )
    assert result["ok"]
    total = sum(row["co2e_tonnes"] for row in result["rows"])
    assert total == 8_133_538
    assert "OR e.facility_id = ?" in result["sql"]


def test_unknown_facility_and_injection_do_not_dump_the_table() -> None:
    tool = _executor()
    unknown = tool.run("query_facility_emissions", {"facility": "Atlantis Arcology", "year": 2023})
    assert unknown["error_code"] == "unknown_facility"
    injected = tool.run(
        "query_facility_emissions",
        {"facility": "fac-cedar-bluff' OR '1'='1", "year": 2023},
    )
    assert injected["error_code"] == "unknown_facility"
    assert "rows" not in injected


def test_northpier_methane_declines() -> None:
    tool = _executor()
    before = tool.run(
        "query_facility_emissions",
        {"facility": "fac-northpier", "year": 2023, "gas": "CH4", "scope": "scope1"},
    )
    after = tool.run(
        "query_facility_emissions",
        {"facility": "fac-northpier", "year": 2024, "gas": "CH4", "scope": "scope1"},
    )
    assert before["rows"][0]["tonnes"] == 710
    assert after["rows"][0]["tonnes"] == 540


def test_conversions() -> None:
    tonnes = convert_units(1, "tonnes", "short tons")
    assert tonnes["ok"]
    assert abs(tonnes["converted"] - 1.10231131) < 1e-6
    energy = convert_units(250, "MMBtu", "therms")
    assert energy["ok"]
    assert energy["converted"] == 2500
    gj = convert_units(250, "MMBtu", "GJ")
    assert gj["ok"]
    assert abs(gj["converted"] - 263.763963155) < 1e-6
    blocked = convert_units(12, "tonnes", "MMBtu")
    assert blocked["error_code"] == "incompatible_dimensions"
    negative = convert_units(-40, "MMBtu", "GJ")
    assert negative["error_code"] == "invalid_value"
    methane = convert_units(1000, "scf", "tonnes")
    assert methane["ok"]
    assert abs(methane["converted"] - 0.01918) < 1e-9


def test_bigquery_sql_is_parameterized() -> None:
    sql, params = build_bigquery_query(
        "apu-aegis-dev",
        "emissions_warehouse",
        "facility_emissions",
        "fac-cedar-bluff' OR 1=1",
        2023,
        "scope1",
        None,
    )
    assert "@facility" in sql
    assert "OR 1=1" not in sql
    assert params[0][2] == "fac-cedar-bluff' OR 1=1"
    try:
        build_bigquery_query("bad project", "ds", "table", None, None, None, None)
    except ValueError:
        return
    raise AssertionError("unsafe identifier was accepted")


def test_grounding_ranks_the_method_document_first() -> None:
    documents = load_json(ROOT / "data" / "corpus.json")["documents"]
    assert isinstance(documents, list)
    search = LocalRegulationSearch(documents)
    result = search.search(
        "What method should we use to quantify compressor-station methane leaks? Cite the approved document."
    )
    assert result["citations"][0]["doc_id"] == "AP-GHG-002"


def test_rag_response_parser() -> None:
    parsed = parse_rag_response(
        {
            "contexts": {
                "contexts": [
                    {"sourceDisplayName": "AP-GHG-002", "text": "Quantify each leak.", "score": 0.8}
                ]
            }
        }
    )
    assert parsed["backend"] == "vertex-rag"
    assert parsed["citations"][0]["doc_id"] == "AP-GHG-002"
