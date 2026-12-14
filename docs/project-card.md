# Project card

## Description

Aegis is a governed agent for emissions questions at a fictional utility. It answers multi-step questions with tools — a facility inventory, approved GHG documents, and unit conversion — and it refuses restricted requests, redacts personal data, and writes an audit record for every model and tool call. The public demo runs in the browser with a simulated model. The same repository is ready to deploy on Google Cloud: Gemini Flash on Vertex AI, Cloud Run, BigQuery, and least-privilege Terraform.

## Bullets

- Python agent with Gemini function calling for inventory queries, retrieval over an approved corpus, and unit conversion
- Guardrails before the model: restricted-request refusal, PII redaction, and a US region allowlist (`us-central1`, `us-south1`)
- Structured audit of every model and tool call, with usage by project and anomaly flags
- Terraform for least-privilege IAM, Workload Identity Federation, Cloud Run, and a BigQuery log sink
- CI runs unit tests, offline agent evals, Terraform plan without cloud credentials, and security scans

## Tech stack

Python, FastAPI, Vertex AI Gemini, BigQuery, Cloud Run, Terraform, GitHub Actions, DuckDB
