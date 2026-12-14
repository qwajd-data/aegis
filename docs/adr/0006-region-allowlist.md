# ADR 0006 — Region allowlist in two places

## Status

Accepted

## Context

A data-residency control that lives only in a prompt is not a control. A control that lives only in an org policy does not see a user who asks the model to "process this in europe-west3" if the API call itself stays in Iowa. And a brand-new personal project may not be allowed to set an org policy.

## Decision

The application refuses a request when the declared region or any region named in the question is outside `us-central1` and `us-south1`. The Vertex client refuses to construct itself in any other location. Terraform creates Cloud Run, BigQuery, Artifact Registry, and Secret Manager in `us-central1`. An optional org policy allows only `in:us-central1-locations` and `in:us-south1-locations`.

Gemini Flash is called in `us-central1`. `us-south1` is on the allowlist for data and for serving. Inference moves there only when the chosen model is offered in that region.

## Consequences

`manage_org_policy` defaults to false so a first apply does not depend on org-policy admin. The application check still holds. Someone with permission to change the Cloud Run region in the console can bypass Terraform until the org policy is on. That is why the policy is in the module, not only in the readme.
