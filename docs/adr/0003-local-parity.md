# ADR 0003 — Fake Gemini and DuckDB for the local path

## Status

Accepted

## Context

Reviewers and CI cannot be required to hold a GCP project. The interesting behavior is which tool the agent selects, how it handles a tool error, and what it refuses. That behavior has to be deterministic.

## Decision

`AEGIS_LLM_MODE=fake` is the default. A deterministic client selects tools from the question and the prior tool results. `AEGIS_DATA_BACKEND=duckdb` loads the same JSON the BigQuery table uses. The Vertex client and the BigQuery client implement the same interfaces and are constructed only when the env vars say so.

The browser demo repeats the fake loop in JavaScript so GitHub Pages needs no server. `tests/fixtures/scenarios.json` is executed by pytest and by `node --test`.

## Consequences

The fake client is not a test of Gemini's judgment. It is a test of the orchestrator, the tools, and the policy. Live mode is the test of the model, and it is skipped unless `AEGIS_LIVE=1`. If the fake router and the browser engine drift, one of those two test runs fails.
