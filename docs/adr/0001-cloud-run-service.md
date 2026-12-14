# ADR 0001 — One service on Cloud Run

## Status

Accepted

## Context

The agent is a single request path: guardrails, one model, three tools, one audit writer. Splitting tools into separate services would add network hops and more identities without a scaling reason. The inventory is small and the corpus is an approved set, not a platform of many agents.

## Decision

Ship one FastAPI process on Cloud Run. Minimum instances are 0. Maximum is 2. Memory is 512Mi. The container listens on 8080 and does not receive unauthenticated public invocations. The runtime service account is not the default compute account.

## Consequences

A change to policy and a change to a tool ship together. That is acceptable while there is one team. A second agent with a different tool allowlist should be a second Cloud Run service reusing this module, not a plugin framework inside this process.
