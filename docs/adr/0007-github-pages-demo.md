# ADR 0007 — GitHub Pages is the public demo

## Status

Accepted

## Context

The project has to be openable by a reviewer with no Google account and no API key. Cloud Run, even at zero instances, is not that surface: it needs a project, billing, and an identity. A paid host is out of scope.

## Decision

`site/` is a static demo deployed by GitHub Actions to GitHub Pages. It runs the same policy, tool selection, and citation rules as the Python fake client. The page says the model is simulated and that production is Vertex AI. On localhost the same page calls the FastAPI service instead.

The Cloud Run workflow remains the production deploy. It is not required for the demo to be up.

## Consequences

Two implementations of the router exist. The shared scenario file is the contract. A change to tool selection has to pass pytest and the Node test. The Pages site cannot call Vertex, by design.
