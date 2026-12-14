"""Turn tool payloads into a short grounded answer. The model does not invent figures."""

from __future__ import annotations

from typing import Any

from aegis.textutil import format_number

_FOOTER = (
    "Figures and documents are synthetic approved content for Ashford Pine Utilities, "
    "a fictional company."
)


def compose_answer(message: str, prior: list[Any]) -> str:
    results = [(item.tool_name, item.tool_result or {}) for item in prior]
    ok_emissions = [
        result
        for name, result in results
        if name == "query_facility_emissions" and result.get("ok")
    ]
    ok_converts = [
        result for name, result in results if name == "convert_units" and result.get("ok")
    ]
    ok_searches = [
        result
        for name, result in results
        if name == "search_approved_documents" and result.get("ok")
    ]
    failed = [result for _, result in results if not result.get("ok")]
    parts: list[str] = []
    if ok_emissions:
        rows: list[dict[str, Any]] = []
        for result in ok_emissions:
            rows.extend(result.get("rows") or [])
        parts.append(_emissions(message, rows))
    if ok_converts:
        parts.append(_conversions(ok_converts))
    if ok_searches:
        parts.append(_documents(ok_searches))
    if failed and not (ok_emissions or ok_converts or ok_searches):
        return " ".join(str(item.get("message") or "The tool failed.") for item in failed)
    if failed:
        parts.append(" ".join(str(item.get("message") or "The tool failed.") for item in failed))
    if not parts:
        return "The tools returned no usable result, so no figure was estimated."
    parts.append(_FOOTER)
    return "\n\n".join(parts)


def _emissions(message: str, rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "The inventory returned no rows for that query."
    lowered = message.lower()
    if "highest" in lowered or "lowest" in lowered:
        return _rank(rows, highest="highest" in lowered)
    facilities = {row["facility_id"] for row in rows}
    years = {row["year"] for row in rows}
    ch4 = [row for row in rows if row["gas"] == "CH4" and row["scope"] == "scope1"]
    if len(facilities) == 1 and len(years) >= 2 and "change" in lowered and len(ch4) >= 2:
        return _change(ch4)
    if len(facilities) == 1:
        return _one_facility(rows)
    return _overview(rows)


def _one_facility(rows: list[dict[str, Any]]) -> str:
    name = rows[0]["facility_name"]
    lines: list[str] = []
    years = sorted({row["year"] for row in rows})
    for year in years:
        year_rows = [row for row in rows if row["year"] == year]
        for scope in sorted({row["scope"] for row in year_rows}):
            subset = [row for row in year_rows if row["scope"] == scope]
            total = sum(float(row["co2e_tonnes"]) for row in subset)
            label = "Scope 1" if scope == "scope1" else "Scope 2"
            gases = []
            for row in sorted(subset, key=lambda item: str(item["gas"])):
                gases.append(
                    f"{row['gas']} {format_number(float(row['tonnes']))} t "
                    f"({format_number(float(row['co2e_tonnes']))} tCO2e)"
                )
            lines.append(
                f"{name} {label} in {year} was {format_number(total)} tCO2e. "
                f"By gas: {'; '.join(gases)}."
            )
    lines.append("CO2e on each row uses the stored AR5 factors (CH4 × 28, N2O × 265).")
    return " ".join(lines)


def _change(rows: list[dict[str, Any]]) -> str:
    ordered = sorted(rows, key=lambda row: int(row["year"]))
    first, last = ordered[0], ordered[-1]
    delta_mass = float(last["tonnes"]) - float(first["tonnes"])
    delta_co2e = float(last["co2e_tonnes"]) - float(first["co2e_tonnes"])
    if delta_mass < 0:
        direction = "decrease"
    elif delta_mass > 0:
        direction = "increase"
    else:
        direction = "no change"
    return (
        f"{first['facility_name']} Scope 1 methane was {format_number(float(first['tonnes']))} tonnes "
        f"({format_number(float(first['co2e_tonnes']))} tCO2e) in {first['year']} and "
        f"{format_number(float(last['tonnes']))} tonnes "
        f"({format_number(float(last['co2e_tonnes']))} tCO2e) in {last['year']}, "
        f"a {direction} of {format_number(abs(delta_mass))} tonnes of methane "
        f"({format_number(abs(delta_co2e))} tCO2e)."
    )


def _rank(rows: list[dict[str, Any]], highest: bool) -> str:
    totals: dict[str, float] = {}
    names: dict[str, str] = {}
    for row in rows:
        key = str(row["facility_id"])
        totals[key] = totals.get(key, 0.0) + float(row["co2e_tonnes"])
        names[key] = str(row["facility_name"])
    ordered = sorted(totals.items(), key=lambda item: item[1], reverse=highest)
    facility_id, total = ordered[0]
    scope = rows[0]["scope"]
    scope_label = "Scope 1" if scope == "scope1" else "Scope 2" if scope == "scope2" else "combined"
    gases = {row["gas"] for row in rows}
    gas = next(iter(gases)) if len(gases) == 1 else "CO2e"
    word = "highest" if highest else "lowest"
    return (
        f"The {word} {scope_label} {gas} total in {rows[0]['year']} is {names[facility_id]} "
        f"at {format_number(total)} tCO2e."
    )


def _overview(rows: list[dict[str, Any]]) -> str:
    totals: dict[str, float] = {}
    names: dict[str, str] = {}
    for row in rows:
        key = str(row["facility_id"])
        totals[key] = totals.get(key, 0.0) + float(row["co2e_tonnes"])
        names[key] = str(row["facility_name"])
    bits = [
        f"{names[key]} {format_number(value)} tCO2e"
        for key, value in sorted(totals.items(), key=lambda item: item[1], reverse=True)[:6]
    ]
    return "Inventory totals: " + "; ".join(bits) + "."


def _conversions(results: list[dict[str, Any]]) -> str:
    bits = []
    for result in results:
        bits.append(
            f"{format_number(float(result['value']))} {result['from_label']} = "
            f"{format_number(float(result['converted']))} {result['to_label']}."
        )
    return "Conversion: " + " ".join(bits)


def _documents(results: list[dict[str, Any]]) -> str:
    lines = ["Approved documents:"]
    seen: list[str] = []
    for result in results:
        for citation in result.get("citations") or []:
            doc_id = str(citation["doc_id"])
            if doc_id in seen:
                continue
            seen.append(doc_id)
            excerpt = str(citation["excerpt"]).strip()
            lines.append(f"{doc_id} ({citation['title']}): {excerpt}")
    if len(lines) == 1:
        return "No approved document matched that question."
    return "\n".join(lines)
