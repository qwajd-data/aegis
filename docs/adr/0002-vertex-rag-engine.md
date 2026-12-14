# ADR 0002 — Vertex AI RAG Engine for the approved corpus

## Status

Accepted

## Context

The agent must quote an approved document, not the open web. Three options were real:

- Vertex AI Search, which fits a large multi-app enterprise index
- A self-managed embedding index, which means we operate the index, the region, and the rebuild
- Vertex AI RAG Engine, which is a corpus tied to a project and a region, with chunk-level retrieval the tool can audit

The corpus here is a small controlled set: methods, conversion rules, and the agent-use policy.

## Decision

Use Vertex AI RAG Engine in `us-central1` when `AEGIS_RAG_CORPUS` is set. The tool calls `retrieveContexts` and returns the passages. The model does not run its own retrieval tool, so the audit log shows the search as a tool call.

Until a corpus exists, `AEGIS_RAG_MODE=local` ranks the same documents that ship in the image. The local ranker is what CI and the browser demo use. It is not the production retrieval system.

## Consequences

Grounding quality depends on the corpus staying limited to approved files. A general document dump would make citations look official when they are not. The local ranker can disagree with RAG Engine on ranking. Evals lock the local behavior. A live eval is opt-in.
