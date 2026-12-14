# ADR 0004 — Audit through Cloud Logging, then a sink

## Status

Accepted

## Context

The runtime could insert audit rows into BigQuery itself. That gives a stable schema and a second write path that can fail independently of the answer. It also means the runtime service account can write the audit dataset, so a bug or a prompt that reached a tool could write audit history.

## Decision

The process prints one JSON object per model call and per tool call, with `event_type` `aegis.audit`. Cloud Run parses JSON stdout into `jsonPayload`. A logging sink filters those events into the `aegis_audit` dataset. The sink's writer identity, not the runtime service account, has `roles/bigquery.dataEditor` on that dataset. The runtime account can query the inventory and cannot edit the audit tables.

Looker views are in `analytics/audit_views.sql`. They are applied after the first request creates the sink table, because the sink creates the table and a view that points at a missing table fails the first apply.

## Consequences

The schema is whatever the first consistent JSON payload produced. Adding a field is safe. Renaming a field needs a new view. Local runs keep the same JSON in memory and in an optional file so the demo dashboard does not need the sink.
