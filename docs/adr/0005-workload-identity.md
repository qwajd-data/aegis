# ADR 0005 — Workload Identity Federation for GitHub Actions

## Status

Accepted

## Context

A JSON key for the deployer would sit in GitHub secrets until someone rotated it, and it would not be bound to this repository. Workload Identity Federation issues a short-lived token to a workflow that presents a GitHub OIDC token.

## Decision

The platform module creates a pool `github-actions` and a provider whose issuer is `https://token.actions.githubusercontent.com`. The provider condition is:

```text
assertion.sub == "repo:qwajd-data/gcp-ai-agent-platform:ref:refs/heads/main"
```

The deployer service account trusts that principal. It can push to the Artifact Registry repository and update the Cloud Run service, and it can act as the runtime service account. It cannot read the emissions dataset or administer IAM.

The deploy workflow does not fail when those secrets are missing. It logs a skip and exits 0.

## Consequences

Deploys from pull requests and from other branches do not authenticate. A tag-based release would need a second condition. There is no key to rotate. Rotation means replacing the provider or the binding, which the access-rotation runbook covers.
