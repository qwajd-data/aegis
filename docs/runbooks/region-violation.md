# Runbook: region violation

## What a violation looks like

- An audit row with flag `region_denied`, or a request whose `region` is not `us-central1` or `us-south1`.
- A Cloud Run, BigQuery, Artifact Registry, or Secret Manager resource whose location is outside those regions.
- An org-policy deny in the Cloud Logging console for `constraints/gcp.resourceLocations`.

The application refuses before the model is called. A `region_denied` row should have no model phase.

## Application refusal

1. Read the row. The declared region and any region written in the question are both checked.
2. If the user was trying to analyze data, tell them to resubmit with `us-central1` or `us-south1`. Do not add `europe-*` or `us-east1` to the allowlist to finish a request.
3. If many users hit this, the client is sending the wrong default. Fix the client. The allowlist is `AEGIS_ALLOWED_REGIONS`.

## A resource in the wrong region

1. `gcloud asset search-all-resources --scope=projects/PROJECT --query="location:europe"` or the Cloud Asset inventory, filtered by location.
2. Do not rely on a console edit to "just move" BigQuery. Create the replacement in `us-central1`, copy, then delete the old one.
3. If `manage_org_policy` is false, turn it on after you confirm you have `roles/orgpolicy.policyAdmin` and that `in:us-central1-locations` and `in:us-south1-locations` are accepted. Apply. New resources outside the list will fail.
4. Model calls stay in `us-central1` even when the request region is `us-south1`, until Gemini Flash is offered in `us-south1`. `GOOGLE_CLOUD_LOCATION` must remain on the allowlist. The Vertex client will not start otherwise.

## After

Note the resource and the person who created it. The org policy is what keeps the next one from being created. The application check is what keeps the next prompt from sending data to a model endpoint outside the list.
