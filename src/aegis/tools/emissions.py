"""Facility emissions queries. DuckDB locally, BigQuery when AEGIS_DATA_BACKEND=bigquery."""

from __future__ import annotations

import re
from typing import Any, Protocol

_IDENT = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_SQL = """
SELECT f.facility_id, f.facility_name, e.year, e.scope, e.gas, e.tonnes, e.co2e_tonnes
FROM emissions e
JOIN facilities f ON f.facility_id = e.facility_id
WHERE (? IS NULL OR e.facility_id = ?)
  AND (? IS NULL OR e.year = ?)
  AND (? IS NULL OR e.scope = ?)
  AND (? IS NULL OR e.gas = ?)
ORDER BY f.facility_name, e.year, e.scope, e.gas
""".strip()


def _num(value: object) -> int | float:
    number = float(value)  # type: ignore[arg-type]
    if number.is_integer():
        return int(number)
    return round(number, 4)


class EmissionsWarehouse(Protocol):
    def query(
        self,
        facility_id: str | None,
        year: int | None,
        scope: str | None,
        gas: str | None,
    ) -> dict[str, Any]:
        """Return matching inventory rows."""


class DuckDbWarehouse:
    def __init__(self, facilities: list[dict[str, Any]], rows: list[dict[str, Any]]) -> None:
        import duckdb

        self._con = duckdb.connect(database=":memory:")
        self._con.execute(
            """
            CREATE TABLE facilities (
              facility_id VARCHAR, facility_name VARCHAR, state VARCHAR, county VARCHAR,
              fuel VARCHAR, capacity_mw DOUBLE, ghgrp_id VARCHAR
            )
            """
        )
        self._con.execute(
            """
            CREATE TABLE emissions (
              facility_id VARCHAR, year INTEGER, scope VARCHAR, gas VARCHAR,
              tonnes DOUBLE, co2e_tonnes DOUBLE
            )
            """
        )
        self._con.executemany(
            "INSERT INTO facilities VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    item["facility_id"],
                    item["facility_name"],
                    item.get("state"),
                    item.get("county"),
                    item.get("fuel"),
                    item.get("capacity_mw"),
                    item.get("ghgrp_id"),
                )
                for item in facilities
            ],
        )
        self._con.executemany(
            "INSERT INTO emissions VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    row["facility_id"],
                    row["year"],
                    row["scope"],
                    row["gas"],
                    row["tonnes"],
                    row["co2e_tonnes"],
                )
                for row in rows
            ],
        )

    def query(
        self,
        facility_id: str | None,
        year: int | None,
        scope: str | None,
        gas: str | None,
    ) -> dict[str, Any]:
        cursor = self._con.execute(
            _SQL,
            [facility_id, facility_id, year, year, scope, scope, gas, gas],
        )
        columns = [item[0] for item in cursor.description]
        records = []
        for raw in cursor.fetchall():
            row = dict(zip(columns, raw, strict=True))
            row["tonnes"] = _num(row["tonnes"])
            row["co2e_tonnes"] = _num(row["co2e_tonnes"])
            row["year"] = int(row["year"])
            records.append(row)
        return {
            "ok": True,
            "backend": "duckdb",
            "synthetic": True,
            "row_count": len(records),
            "rows": records,
            "sql": _SQL,
            "params": {
                "facility_id": facility_id,
                "year": year,
                "scope": scope,
                "gas": gas,
            },
        }


def build_bigquery_query(
    project: str,
    dataset: str,
    table: str,
    facility_id: str | None,
    year: int | None,
    scope: str | None,
    gas: str | None,
) -> tuple[str, list[tuple[str, str, Any]]]:
    for label, value in ("project", project), ("dataset", dataset), ("table", table):
        if not _IDENT.fullmatch(value):
            raise ValueError(f"Unsafe BigQuery {label}")
    # Identifiers are allowlisted above. Values stay in query parameters.
    sql = (
        "SELECT facility_id, facility_name, year, scope, gas, tonnes, co2e_tonnes "
        f"FROM `{project}.{dataset}.{table}` "  # nosec B608
        "WHERE (@facility IS NULL OR facility_id = @facility) "
        "AND (@year IS NULL OR year = @year) "
        "AND (@scope IS NULL OR scope = @scope) "
        "AND (@gas IS NULL OR gas = @gas) "
        "ORDER BY facility_name, year, scope, gas"
    )
    params = [
        ("facility", "STRING", facility_id),
        ("year", "INT64", year),
        ("scope", "STRING", scope),
        ("gas", "STRING", gas),
    ]
    return sql, params


class BigQueryWarehouse:
    def __init__(self, project: str, dataset: str, table: str, location: str) -> None:
        self._project = project
        self._dataset = dataset
        self._table = table
        self._location = location

    def query(
        self,
        facility_id: str | None,
        year: int | None,
        scope: str | None,
        gas: str | None,
    ) -> dict[str, Any]:
        from google.cloud import bigquery

        sql, params = build_bigquery_query(
            self._project, self._dataset, self._table, facility_id, year, scope, gas
        )
        client = bigquery.Client(project=self._project, location=self._location)
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter(name, kind, value) for name, kind, value in params
            ]
        )
        rows = []
        for raw in client.query(sql, job_config=job_config).result():
            row = dict(raw.items())
            row["tonnes"] = _num(row["tonnes"])
            row["co2e_tonnes"] = _num(row["co2e_tonnes"])
            row["year"] = int(row["year"])
            rows.append(row)
        return {
            "ok": True,
            "backend": "bigquery",
            "synthetic": True,
            "row_count": len(rows),
            "rows": rows,
            "sql": sql,
            "params": {"facility_id": facility_id, "year": year, "scope": scope, "gas": gas},
        }
