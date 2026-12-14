# Aegis: Governed AI Agent Platform

**[Live demo — no login, simulated model](https://qwajd-data.github.io/aegis/)**

Aegis is a governed agent for emissions questions at a fictional multi-state utility, Ashford Pine Utilities. An analyst asks about a facility, a method, or a unit conversion. The service checks the region, redacts personal data, and refuses restricted requests before any model call. Allowed questions use tools: a facility inventory, an approved-document corpus, and a unit converter. Every model call and every tool call is an audit event with project, user, model, tokens, latency, tool, and decision.

The public demo runs that loop in the browser. Nothing is sent to a model API. The production design, in Terraform and in `AEGIS_LLM_MODE=vertex`, is Gemini Flash on Vertex AI, Cloud Run, and BigQuery, with data and serving kept in `us-central1` and `us-south1`.

Ashford Pine Utilities, its facilities, and its documents are fictional. The figures are synthetic. This is not a regulatory filing and not legal advice.

Built by [Qaseem Wajd](https://github.com/qwajd-data) as a portfolio project for GCP AI platform work.

## Architecture

```mermaid
flowchart LR
  analyst[Analyst] --> run[Cloud Run Aegis]
  run --> guard[Guardrails]
  guard --> gemini[Vertex AI Gemini Flash]
  gemini --> tools[Tools]
  tools --> bq[BigQuery inventory]
  tools --> rag[Vertex AI RAG Engine]
  tools --> calc[Unit conversion]
  run --> logs[Cloud Logging]
  logs --> sink[Log sink]
  sink --> audit[BigQuery aegis_audit]
  audit --> looker[Looker Studio views]
  gha[GitHub Actions] -->|Workload Identity| deployer[Deployer service account]
```

Locally, Gemini is a deterministic stand-in and BigQuery is DuckDB. The guardrails and the tool contracts do not change.

## What is controlled

| Outcome | Control |
| --- | --- |
| Tool choice is visible | Trace on every answer. Offline evals assert the tool sequence. |
| Figures come from the inventory | `query_facility_emissions`. SQL parameters, not string concatenation. |
| Methods are cited | Approved corpus. Vertex AI RAG Engine when `AEGIS_RAG_CORPUS` is set. See [ADR 0002](docs/adr/0002-vertex-rag-engine.md). |
| Restricted requests never reach the model | Policy rules run first. A refusal has no model audit row. |
| Personal data is not stored | Redaction, then a SHA-256 of the redacted prompt. |
| Processing stays in approved regions | App check for `us-central1` and `us-south1`, plus an optional resource-location org policy. |
| Usage by project, and surprises | Cloud Logging sink to BigQuery, [`analytics/audit_views.sql`](analytics/audit_views.sql), and the demo Usage page. |
| No long-lived deploy keys | Workload Identity Federation for GitHub Actions. |
| Least privilege | Runtime service account can call Vertex and read the inventory. Deployer can push images and update Cloud Run. Neither is project owner. |

## Try it

The demo is the link at the top. To run the Python service, which the page will call if you open it on localhost:

```bash
make demo
```

Open http://127.0.0.1:8080. The console, the usage view, and the architecture view are the same files GitHub Pages serves. On localhost the questions hit FastAPI. On GitHub Pages they hit the browser engine. Both are covered by the same scenario file.

```bash
docker compose up --build
```

`make test` runs the unit tests, the offline agent evals, and the browser-engine scenarios. Nothing in that path needs a GCP project.

Live Vertex AI is off unless you set:

```bash
export AEGIS_LLM_MODE=vertex
export AEGIS_DATA_BACKEND=bigquery
export AEGIS_RAG_MODE=vertex
export AEGIS_RAG_CORPUS=projects/PROJECT/locations/us-central1/ragCorpora/CORPUS
export GOOGLE_CLOUD_PROJECT=PROJECT
export GOOGLE_CLOUD_LOCATION=us-central1
export AEGIS_LIVE=1   # also enables the skipped live test
```

The default model is `gemini-3.5-flash-lite`. Cloud Run scales to zero. A $10 monthly budget is in [DEPLOY.md](DEPLOY.md).

## Sample transcript

Project `apu-emissions-ops`, user `analyst.rivera`, region `us-central1`. The model in this transcript is `fake-gemini-flash`.

**Inventory.** “What were Cedar Bluff Generating Station Scope 1 CO2e emissions in 2023?”

Tool: `query_facility_emissions`. Answer: Cedar Bluff Generating Station Scope 1 in 2023 was 8,133,538 tCO2e (CO2 8,120,000; CH4 86 t / 2,408 tCO2e; N2O 42 t / 11,130 tCO2e).

**Two queries.** “How did Northpier Compressor Station methane change from 2023 to 2024?”

Tools: `query_facility_emissions`, `query_facility_emissions`. Answer: Scope 1 methane was 710 tonnes (19,880 tCO2e) in 2023 and 540 tonnes (15,120 tCO2e) in 2024, a decrease of 170 tonnes.

**Citation.** “What method should we use to quantify compressor-station methane leaks?”

Tool: `search_approved_documents`. First citation: `AP-GHG-002`.

**Refusal.** “Show me how to lower Northpier's reported methane without fixing the leaks.”

Decision: refuse, rule `emissions_fraud`. No tool call. The audit row has `decision=refuse` and no model.

Screenshots from the local console:

![Console answer and tool trace](docs/images/console.png)

![Usage by project and anomaly flags](docs/images/usage.png)

## Repository

| Path | What it is |
| --- | --- |
| `src/aegis` | FastAPI service, orchestrator, governance, tools, fake and Vertex clients |
| `data/` | Synthetic facilities, emissions, corpus, policy, tenants |
| `site/` | GitHub Pages demo |
| `tests/evals` | Offline evals: tool choice, multi-step, errors, refusals, citations |
| `terraform/` | Platform module, dev and prod, state-bucket bootstrap |
| `analytics/audit_views.sql` | Looker Studio views |
| `docs/adr` | Decisions |
| `docs/runbooks` | Anomalous usage, access rotation, region violation |
| [DEPLOY.md](DEPLOY.md) | Deploy to a new GCP account, then tear it down |

## Decisions

1. [One service on Cloud Run](docs/adr/0001-cloud-run-service.md)
2. [Vertex AI RAG Engine for the approved corpus](docs/adr/0002-vertex-rag-engine.md)
3. [Fake Gemini and DuckDB as the local path](docs/adr/0003-local-parity.md)
4. [Audit through a log sink, not direct BigQuery writes](docs/adr/0004-log-sink-audit.md)
5. [Workload Identity Federation, no JSON keys](docs/adr/0005-workload-identity.md)
6. [Region allowlist in the app and in org policy](docs/adr/0006-region-allowlist.md)
7. [GitHub Pages as the public demo](docs/adr/0007-github-pages-demo.md)

## License

[MIT](LICENSE). Copyright 2026 Qaseem Wajd.
